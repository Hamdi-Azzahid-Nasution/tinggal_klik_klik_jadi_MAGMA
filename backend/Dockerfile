FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Install Python dependencies first for better layer caching
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend source, GIS analysis script, and required datasets/snapshots
COPY backend /app/backend
COPY script /app/script
COPY data/raw/bandara_jatim.json /app/data/raw/bandara_jatim.json
COPY data/raw/jatim.geojson /app/data/raw/jatim.geojson
COPY data/raw/batas_kecamatan_jatim.geojson /app/data/raw/batas_kecamatan_jatim.geojson

# Remove any accidental local env/test cache files if present
RUN rm -f /app/backend/.env /app/backend/.env.* && \
    addgroup --system appgroup && \
    adduser --system --ingroup appgroup appuser && \
    chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=5)"

CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
