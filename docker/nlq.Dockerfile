# syntax=docker/dockerfile:1
# Natural-language query service (FastAPI + Claude tool calling).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY nlq/requirements.txt nlq/requirements.txt
RUN pip install --no-cache-dir -r nlq/requirements.txt

COPY nlq nlq
RUN useradd --create-home app && mkdir -p data/logs && chown -R app /app
USER app

EXPOSE 8100
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8100/health').status==200 else 1)"
CMD ["python", "-m", "nlq"]
