FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y curl unzip && rm -rf /var/lib/apt/lists/*
COPY --from=caddy:2-alpine /usr/bin/caddy /usr/bin/caddy

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONPATH=/app
ENV HOST_API="app-oc-fullimex-867045538787.southamerica-west1.run.app"
ENV API_URL="https://${HOST_API}"

RUN reflex init && \
    reflex export --frontend-only --no-zip && \
    if [ -d "/app/.web/build/client" ]; then mkdir -p /app/.web/_static && cp -r /app/.web/build/client/* /app/.web/_static/; fi

EXPOSE 8080

ENV LOCAL_PING="127.0.0.1:8000/ping"
CMD ["sh", "-c", "reflex run --env prod --backend-only --backend-port 8000 & until curl -s http://${LOCAL_PING} > /dev/null; do sleep 1; done && caddy run --config /app/Caddyfile --adapter caddyfile"]
