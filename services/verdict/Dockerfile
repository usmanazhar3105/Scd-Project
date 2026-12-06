# Security scanning step (Trivy):
# Run Trivy vulnerability scan before pushing image:
#   trivy image --severity HIGH,CRITICAL idea-validator-
# Scan notes:
# - Minimal attack surface using python:3.12-slim base
# - Runs as unprivileged non-root user 'app'
# - Multi-stage build discards compilation tools and cache

FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
FROM python:3.12-slim
RUN useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY src/ ./src/
ENV WEIGHTS_PATH=/app/config/weights.json
USER app
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
