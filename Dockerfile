FROM python:3.12-slim
WORKDIR /app
# OpenCV (used by the OCR engine) needs these system libraries
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY frontend ./frontend
COPY samples ./samples
ENV PORT=8000
EXPOSE 8000
# Cloud Run / Render / Railway inject $PORT
CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT}"]
