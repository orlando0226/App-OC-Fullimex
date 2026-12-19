FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y curl unzip gnupg && \
    curl -1sLf 'https://cloudsmith.io' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg && \
    curl -1sLf 'https://cloudsmith.io' | tee /etc/apt/sources.list.d/caddy-stable.list && \
    apt-get update && apt-get install -y caddy && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN reflex init
RUN reflex export --frontend-only --no-zip

EXPOSE 8080

CMD ["sh", "-c", "reflex run --env prod --backend-only --backend-port 8000 & caddy run --config /app/Caddyfile"]
