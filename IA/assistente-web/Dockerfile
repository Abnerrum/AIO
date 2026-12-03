FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    HOME=/home/aio

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gosu nodejs npm \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY IA/assistente-web/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && playwright install --with-deps chromium \
    && npm install --global @anthropic-ai/claude-code \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY IA/assistente-web/ ./
COPY IA/assistente-web/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN useradd --create-home --shell /usr/sbin/nologin aio \
    && chmod 0755 /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /data /home/aio/.claude \
    && chown -R aio:aio /app /data /home/aio

EXPOSE 5050
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:5050", "--workers", "1", "--threads", "8", "--timeout", "0", "--access-logfile", "-", "--error-logfile", "-", "painel:app"]
