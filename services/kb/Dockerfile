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
# CPU build of torch first: the default one pulls several GB of CUDA libraries.
RUN pip install --no-cache-dir --prefix=/install torch --index-url https://download.pytorch.org/whl/cpu
RUN PYTHONPATH=/install/lib/python3.12/site-packages pip install --no-cache-dir --prefix=/install -r requirements.txt
FROM python:3.12-slim
RUN useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY src/ ./src/
USER app
# Bake the reranker into the image. In Kubernetes the NetworkPolicy gives kb no
# internet access, so a download at start would hang and the probes would restart it.
ENV HF_HOME=/home/app/.cache/huggingface
RUN python -c "from sentence_transformers import CrossEncoder; CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"
ENV HF_HUB_OFFLINE=1
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
