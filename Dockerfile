FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg nodejs npm ca-certificates \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Dados (memoria, videos, energia) ficam no volume do Railway montado em /data
ENV PYTHONUNBUFFERED=1 VILA_DADOS=/data
CMD ["python", "vila.py"]
