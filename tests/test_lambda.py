"""The Lambda handler, driven by the events API Gateway sends."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from invoke_lambda import event  # noqa: E402

from app.lambda_handler import handler  # noqa: E402
from app.service import EXAMPLE  # noqa: E402


def test_health_through_lambda():
    r = handler(event("GET", "/health"), None)
    assert r["statusCode"] == 200
    assert json.loads(r["body"])["status"] == "ok"


def test_predict_through_lambda_matches_the_app():
    from fastapi.testclient import TestClient

    from app.service import app

    r = handler(event("POST", "/predict", EXAMPLE), None)
    assert r["statusCode"] == 200
    assert json.loads(r["body"]) == TestClient(app).post("/predict", json=EXAMPLE).json()


def test_invalid_input_through_lambda():
    r = handler(event("POST", "/predict", {"code_module": "BBB"}), None)
    assert r["statusCode"] == 422


def test_docs_are_served():
    r = handler(event("GET", "/openapi.json"), None)
    assert r["statusCode"] == 200
    assert "/predict" in json.loads(r["body"])["paths"]
