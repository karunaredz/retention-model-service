"""The early-warning model as a web service.

The same app runs in three places:
  locally         uvicorn app.service:app
  any container   Dockerfile (used for Render)
  AWS Lambda      Dockerfile.lambda, through the handler in app/lambda_handler.py
"""

from __future__ import annotations

from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from . import __version__
from .model import ModelError, load

MAX_BATCH = 1000

EXAMPLE = {
    "highest_education": "A Level or Equivalent",
    "code_module": "BBB",
    "num_of_prev_attempts": 0,
    "studied_credits": 60,
    "registration_day": -40,
    "clicks_before_start": 25,
    "clicks_to_date": 60,
    "active_days_to_date": 6,
    "resources_to_date": 12,
    "days_since_last_active": 9,
    "clicks_last_2_weeks": 8,
    "n_due_to_date": 1,
    "n_submitted_to_date": 0,
    "n_missing_to_date": 1,
    "mean_score_to_date": None,
    "n_late_to_date": 0,
}


class StudentFeatures(BaseModel):
    """What is known about a student 28 days into the course."""

    highest_education: Literal[
        "No Formal quals",
        "Lower Than A Level",
        "A Level or Equivalent",
        "HE Qualification",
        "Post Graduate Qualification",
    ]
    code_module: str = Field(min_length=1, max_length=10, description="Module code, e.g. 'BBB'")
    num_of_prev_attempts: int = Field(ge=0, le=20)
    studied_credits: int = Field(gt=0, le=1000)
    registration_day: int | None = Field(
        default=None,
        ge=-400,
        le=28,
        description="Day registered, counted from the course start (negative = before)",
    )
    clicks_before_start: int = Field(ge=0)
    clicks_to_date: int = Field(ge=0)
    active_days_to_date: int = Field(ge=0, le=28)
    resources_to_date: int = Field(ge=0)
    days_since_last_active: int | None = Field(
        default=None, ge=0, description="Leave empty if the student has never been active"
    )
    clicks_last_2_weeks: int = Field(ge=0)
    n_due_to_date: int = Field(ge=0)
    n_submitted_to_date: int = Field(ge=0)
    n_missing_to_date: int = Field(ge=0)
    mean_score_to_date: float | None = Field(default=None, ge=0, le=100)
    n_late_to_date: int = Field(ge=0)

    model_config = {"json_schema_extra": {"example": EXAMPLE}}


class RiskScore(BaseModel):
    score: float = Field(description="Model score, used to rank students by risk")
    flagged: bool = Field(description="True if the score is in the top band for the module")
    threshold: float = Field(description="Score threshold for the student's module")
    known_module: bool = Field(description="False if the module was not in the training data")


app = FastAPI(
    title="Student early-warning model",
    version=__version__,
    description=(
        "Scores students 28 days into a course for the risk of not passing. Trained on the "
        "public Open University Learning Analytics dataset. A demonstration of the model in "
        "[student-retention-model](https://github.com/karunaredz/student-retention-model): "
        "for use alongside staff judgement to offer support, never to disadvantage a student."
    ),
)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict:
    try:
        m = load()
    except ModelError as err:
        raise HTTPException(status_code=503, detail=str(err)) from err
    return {"status": "ok", "model": m.meta["model_name"], "trained_at": m.meta["trained_at"]}


@app.get("/model-info")
def model_info() -> dict:
    meta = load().meta
    keys = (
        "model_name",
        "hyperparameters",
        "scikit_learn_version",
        "trained_at",
        "cutoff_day",
        "capacity",
        "flag_policy",
        "threshold",
        "module_thresholds",
        "target",
        "evaluation",
    )
    return {k: meta[k] for k in keys}


def score(students: list[StudentFeatures]) -> list[RiskScore]:
    m = load()
    frame = pd.DataFrame([s.model_dump() for s in students])[m.features]
    frame = frame.astype({c: "float64" for c in m.meta["numeric_features"]})
    scores = m.pipeline.predict_proba(frame)[:, 1]
    thresholds = m.meta["module_thresholds"]
    out = []
    for s, p in zip(students, scores, strict=True):
        known = s.code_module in thresholds
        t = thresholds.get(s.code_module, m.meta["threshold"])
        out.append(
            RiskScore(
                score=round(float(p), 4), flagged=bool(p >= t), threshold=t, known_module=known
            )
        )
    return out


@app.post("/predict", response_model=RiskScore)
def predict(student: StudentFeatures) -> RiskScore:
    return score([student])[0]


@app.post("/predict/batch", response_model=list[RiskScore])
def predict_batch(students: list[StudentFeatures]) -> list[RiskScore]:
    if not students:
        raise HTTPException(status_code=422, detail="Send at least one student")
    if len(students) > MAX_BATCH:
        raise HTTPException(status_code=413, detail=f"Send at most {MAX_BATCH} students")
    return score(students)
