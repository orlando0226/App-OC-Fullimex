FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y curl unzip && rm -rf /var/lib/apt/lists/*
COPY --from=caddy:2-alpine /usr/bin/caddy /usr/bin/caddy

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONPATH=/app
ARG API_URL=http://localhost:8000
ENV API_URL=$API_URL

RUN ls -la /app/app_pedidos && python -c "import app_pedidos.app_pedidos"
RUN reflex init
RUN reflex export --frontend-only --no-zip && \
    if [ -d "/app/.web/build/client" ]; then mkdir -p /app/.web/_static && cp -r /app/.web/build/client/* /app/.web/_static/; fi

EXPOSE 8080

CMD ["sh", "-c", "reflex run --env prod --backend-only --backend-port 8000 & caddy run --config /app/Caddyfile"]

