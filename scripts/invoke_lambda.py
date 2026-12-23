"""Invoke the Lambda container through the Runtime Interface Emulator.

Sends the same API Gateway (HTTP API, payload v2.0) events that AWS would send, and
checks the responses. Used in CI and for local testing:

    docker run --rm -p 9000:8080 retention-model-lambda
    python scripts/invoke_lambda.py http://localhost:9000
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request

sys.path.insert(0, ".")
from app.service import EXAMPLE  # noqa: E402


def event(method: str, path: str, body: dict | None = None) -> dict:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"content-type": "application/json", "host": "localhost"},
        "requestContext": {
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "invoke_lambda",
            },
            "stage": "$default",
            "requestId": "local",
            "routeKey": "$default",
            "accountId": "000000000000",
            "apiId": "local",
            "domainName": "localhost",
            "domainPrefix": "localhost",
            "time": "",
            "timeEpoch": 0,
        },
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


def invoke(base: str, ev: dict, retries: int = 20) -> dict:
    url = base.rstrip("/") + "/2015-03-31/functions/function/invocations"
    data = json.dumps(ev).encode()
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, method="POST")
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(1)
    raise RuntimeError("unreachable")


def main(base: str) -> None:
    health = invoke(base, event("GET", "/health"))
    assert health["statusCode"] == 200, health
    print("health:", health["body"])

    pred = invoke(base, event("POST", "/predict", EXAMPLE))
    assert pred["statusCode"] == 200, pred
    body = json.loads(pred["body"])
    assert 0 <= body["score"] <= 1 and isinstance(body["flagged"], bool), body
    print("predict:", body)

    bad = invoke(base, event("POST", "/predict", {"code_module": "BBB"}))
    assert bad["statusCode"] == 422, bad
    print("invalid input rejected with 422")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:9000")
