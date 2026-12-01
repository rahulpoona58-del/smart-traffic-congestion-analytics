FROM python:3.10-slim

# Prevent Python from writing pyc files to disk and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies required by OpenCV headless
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libglib2.0-0 \
    libgthread-2.0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements from backend folder and install
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend codebase
COPY backend/ /app/

# Copy AI modules and database SQL files from root context
COPY ai_models/ /app/ai_models/
COPY database/ /app/database/

# Expose default Flask port
EXPOSE 5000

# Start server
CMD ["python", "run.py"]
