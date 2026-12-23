"""AWS Lambda entry point.

Mangum translates API Gateway events into ASGI requests for the FastAPI app, so the
service behaves the same on Lambda as anywhere else. The model is loaded at import
time, during Lambda's init phase, so the first request does not pay for it.
"""

from mangum import Mangum

from .model import load
from .service import app

load()
handler = Mangum(app, lifespan="off")
