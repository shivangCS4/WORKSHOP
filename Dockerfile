FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends git ca-certificates && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY core ./core
COPY analytics ./analytics
COPY harness ./harness
COPY sample_shop_app ./sample_shop_app
COPY wiki ./wiki
COPY generated_tasks ./generated_tasks
COPY workflows ./workflows

RUN useradd -m -u 10001 forgebench && \
    mkdir -p /tmp/fb_ingest && \
    chown -R forgebench:forgebench /app /tmp/fb_ingest

USER forgebench

EXPOSE 8000

CMD ["sh", "-c", "uvicorn core.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
