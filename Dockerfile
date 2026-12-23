# The service as a plain web container: deployed on Render (render.yaml), and runs on any
# container host. The port comes from $PORT, which Render sets; 8000 otherwise.
#
#   docker build -t retention-model-service .
#   docker run --rm -p 8000:8000 retention-model-service
#   open http://localhost:8000/docs

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Run as an unprivileged user, not root.
RUN useradd --create-home --uid 1000 app
WORKDIR /home/app/service

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY model ./model
RUN chown -R app:app /home/app
USER app

ENV PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health')"

CMD ["sh", "-c", "exec uvicorn app.service:app --host 0.0.0.0 --port \"$PORT\""]
