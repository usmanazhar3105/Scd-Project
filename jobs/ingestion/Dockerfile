FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src ./src
RUN useradd -m -u 1000 app
USER app

# Entrypoint default command: drain queue and process up to 1500 items
ENTRYPOINT ["python", "-m", "src.main"]
CMD ["--queue-limit", "1500"]
