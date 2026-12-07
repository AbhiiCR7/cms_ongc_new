# SmartDesk API for Linux servers (Debian based, amd64).
# Build: docker compose -f compose.prod.yaml build
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Tesseract reads text from screenshots and scanned PDFs (English and Hindi).
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin \
 && rm -rf /var/lib/apt/lists/*

# The app never runs as root.
RUN groupadd --system --gid 10001 smartdesk \
 && useradd --system --uid 10001 --gid smartdesk --home-dir /srv/smartdesk --no-create-home smartdesk

WORKDIR /srv/smartdesk/backend
COPY requirements.lock.txt .
RUN pip install -r requirements.lock.txt

COPY . .
# Uploads live on their own volume, outside the code.
RUN mkdir -p /srv/smartdesk/uploads && chown smartdesk:smartdesk /srv/smartdesk/uploads

USER smartdesk
EXPOSE 8000

# Database changes are applied, then the server starts with WEB_WORKERS processes
# (about one per CPU core; measured in docs/TESTING.md). --proxy-headers: the real
# client address comes from Nginx (only Nginx can reach this container).
ENV WEB_WORKERS=4
CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WEB_WORKERS} --proxy-headers --forwarded-allow-ips=*"]

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).status != 200)"
