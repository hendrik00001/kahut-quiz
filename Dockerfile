FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY . .
COPY config/settings.example.json config/settings.json

RUN python -m pip install --no-cache-dir . \
    && groupadd --system quiz \
    && useradd --system --gid quiz --home-dir /app quiz \
    && mkdir -p /app/logs \
    && chown -R quiz:quiz /app

USER quiz

EXPOSE 8000

CMD ["python", "main.py"]
