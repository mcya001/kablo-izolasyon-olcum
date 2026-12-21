FROM python:3.11-slim

# OpenCV headless sürümü bile libglib kütüphanesine ihtiyaç duyabilir.
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app

# Örnek görüntüler ve çıktılar docker-compose ile birimden bağlanır.
ENV DATA_DIR=/app/data \
    OUTPUT_DIR=/app/outputs \
    MPLBACKEND=Agg
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
