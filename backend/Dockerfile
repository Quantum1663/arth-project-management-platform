FROM python:3.12-slim

# Don't write .pyc files; print logs immediately (no buffering)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first: this layer is cached until requirements.txt changes
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Run as a non-root user
RUN useradd --create-home appuser && chmod +x scripts/entrypoint.sh \
    && mkdir -p /app/uploads && chown appuser:appuser /app/uploads
USER appuser

EXPOSE 8000
ENTRYPOINT ["./scripts/entrypoint.sh"]
# Hosting platforms (e.g. Render) tell the app which port to use via $PORT
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips=*"]
