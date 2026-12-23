# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home archive
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY apps/api/requirements.txt /app/apps/api/requirements.txt
RUN pip install --no-cache-dir -r apps/api/requirements.txt
COPY packages/engine /app/packages/engine
COPY apps/api /app/apps/api
RUN pip install --no-cache-dir --no-deps -e packages/engine -e apps/api
WORKDIR /app/apps/api
USER archive
CMD ["uvicorn", "archive_api.main:app", "--host", "0.0.0.0", "--timeout-keep-alive", "75", "--port", "8000"]

FROM runtime AS test
USER root
RUN pip install --no-cache-dir pytest==9.2.0 pytest-xdist==3.9.0
USER archive
