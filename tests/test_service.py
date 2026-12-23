import json
import shutil

import pytest
from fastapi.testclient import TestClient

from app import model as model_mod
from app.service import EXAMPLE, MAX_BATCH, app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_predict_returns_a_valid_score():
    r = client.post("/predict", json=EXAMPLE)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["score"] <= 1
    assert body["known_module"] is True
    assert body["flagged"] == (body["score"] >= body["threshold"])


def test_engaged_student_scores_lower():
    engaged = dict(
        EXAMPLE,
        clicks_to_date=600,
        active_days_to_date=20,
        days_since_last_active=0,
        clicks_last_2_weeks=200,
        n_submitted_to_date=1,
        n_missing_to_date=0,
        mean_score_to_date=80,
    )
    low, high = client.post("/predict/batch", json=[engaged, EXAMPLE]).json()
    assert low["score"] < high["score"]


def test_scores_match_the_pipeline_directly():
    import pandas as pd

    m = model_mod.load()
    frame = pd.DataFrame([EXAMPLE])[m.features].astype(
        {c: "float64" for c in m.meta["numeric_features"]}
    )
    direct = round(float(m.pipeline.predict_proba(frame)[0, 1]), 4)
    assert client.post("/predict", json=EXAMPLE).json()["score"] == direct


def test_unknown_module_uses_the_overall_threshold():
    body = client.post("/predict", json=dict(EXAMPLE, code_module="ZZZ")).json()
    assert body["known_module"] is False
    assert body["threshold"] == model_mod.load().meta["threshold"]


@pytest.mark.parametrize(
    "bad",
    [
        {"code_module": "BBB"},
        dict(EXAMPLE, highest_education="Doctorate"),
        dict(EXAMPLE, clicks_to_date=-1),
        dict(EXAMPLE, active_days_to_date=40),
    ],
)
def test_invalid_input_is_rejected(bad):
    assert client.post("/predict", json=bad).status_code == 422


def test_batch_limits():
    assert client.post("/predict/batch", json=[]).status_code == 422
    assert client.post("/predict/batch", json=[EXAMPLE] * (MAX_BATCH + 1)).status_code == 413


def test_model_info_reports_the_evaluation():
    info = client.get("/model-info").json()
    assert info["evaluation"]["test_presentation"] == "2014J"
    assert info["scikit_learn_version"] == "1.10.0"


def test_tampered_model_is_refused(tmp_path):
    d = tmp_path / "model"
    shutil.copytree(model_mod.MODEL_DIR, d)
    with open(d / "model.joblib", "ab") as f:
        f.write(b"tampered")
    with pytest.raises(model_mod.ModelError, match="Checksum mismatch"):
        model_mod.load.__wrapped__(d)


def test_calibrated_model_is_refused(tmp_path):
    d = tmp_path / "model"
    shutil.copytree(model_mod.MODEL_DIR, d)
    meta = json.loads((d / "metadata.json").read_text())
    meta["calibration_method"] = "isotonic"
    (d / "metadata.json").write_text(json.dumps(meta))
    # Update the checksum so the calibration check, not the hash check, is what fails.
    lines = [f"{model_mod.sha256(d / n)}  {n}" for n in ("model.joblib", "metadata.json")]
    (d / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    with pytest.raises(model_mod.ModelError, match="uncalibrated"):
        model_mod.load.__wrapped__(d)


def test_smoke_test_example_matches_the_service():
    from pathlib import Path

    path = Path(__file__).parents[1] / "scripts" / "example_student.json"
    assert json.loads(path.read_text()) == EXAMPLE
