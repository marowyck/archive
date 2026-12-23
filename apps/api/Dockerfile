# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home archive \
 && mkdir -p /models/multilingual-e5-small
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ORT_DISABLE_TELEMETRY=1
# multilingual-e5-small, MIT. In the image, so no document or question leaves the server.
ARG MODEL=https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78
ADD --chmod=644 --checksum=sha256:f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193 $MODEL/onnx/model_quantized.onnx /models/multilingual-e5-small/model.onnx
ADD --chmod=644 --checksum=sha256:0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39 $MODEL/tokenizer.json /models/multilingual-e5-small/tokenizer.json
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
