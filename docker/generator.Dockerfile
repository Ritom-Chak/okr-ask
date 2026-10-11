# syntax=docker/dockerfile:1
# Synthetic data generator. Run through docker compose (profile "tools").
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY generator/requirements.txt generator/requirements.txt
RUN pip install --no-cache-dir -r generator/requirements.txt

COPY generator generator
# The tests compare generated columns with the TypeORM entities.
COPY src/common/entity src/common/entity

ENTRYPOINT ["python", "-m", "generator"]
