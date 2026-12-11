FROM python:3.11-slim

WORKDIR /app

# System deps needed by shapely + asyncpg
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgeos-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    email-validator \
    aiosqlite

# Copy application code
COPY . .

# Create media directories
RUN mkdir -p media/attendance media/activities

EXPOSE 8000

# Run migrations then start uvicorn
CMD alembic upgrade head && \
    uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1
