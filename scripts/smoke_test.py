"""Check a running deployment over HTTP.

python scripts/smoke_test.py https://retention-model.onrender.com
python scripts/smoke_test.py https://<api-id>.execute-api.ap-southeast-2.amazonaws.com
"""

from __future__ import annotations

import json
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

try:  # Use certifi's certificates where available: some Python installs ship without any.
    import certifi

    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()

EXAMPLE = json.loads((Path(__file__).parent / "example_student.json").read_text())


def call(url: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"content-type": "application/json"},
        method="POST" if body is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=60, context=SSL_CONTEXT) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def wait_for(url: str, seconds: int = 300) -> tuple[int, dict]:
    """Retry while a container starts or a sleeping free service wakes up."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            status, body = call(url)
            if status == 200:
                return status, body
            reason = f"HTTP {status}"
        except (OSError, json.JSONDecodeError) as err:
            status, body, reason = None, {}, f"{type(err).__name__}: {err}"
        if time.monotonic() > deadline:
            sys.exit(f"No healthy response from {url} after {seconds} s. Last error: {reason}")
        print(f"waiting for the service ({reason})", flush=True)
        time.sleep(5)


def main(base: str) -> None:
    base = base.rstrip("/")
    status, health = wait_for(f"{base}/health")
    assert status == 200 and health["status"] == "ok", (status, health)
    print("health:", health)
    status, pred = call(f"{base}/predict", EXAMPLE)
    assert status == 200 and 0 <= pred["score"] <= 1, (status, pred)
    print("predict:", pred)
    status, _ = call(f"{base}/predict", {"code_module": "BBB"})
    assert status == 422, status
    print("invalid input rejected with 422")
    print(f"OK: {base}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
