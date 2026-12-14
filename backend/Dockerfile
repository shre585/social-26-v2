FROM python:3.11-slim

# Install system dependencies: ffmpeg and curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy standalone backend package
COPY . .

# Persistent storage & cache defaults
ENV UPLOAD_DIR=/data/uploads
ENV OUTPUT_DIR=/data/outputs
ENV HF_HOME=/data/cache/huggingface
ENV PORT=8000
RUN mkdir -p /data/uploads /data/outputs /data/cache/huggingface

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
