FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./

# Editable: el código se importa desde /app (en dev el bind mount lo
# reemplaza en vivo; sin -e, los CLIs arq/uvicorn resolvían la copia stale
# de site-packages y el hot-reload era ilusorio).
RUN pip install --no-cache-dir -e .

EXPOSE 8000

# WEB_CONCURRENCY: procesos uvicorn. Cada uno es 1 event loop = techo de
# 1 core; sin esto un solo proceso satura bajo carga concurrente (ver
# pruebas de carga). --reload (dev, docker-compose.override.yml) fuerza
# un solo proceso y no admite --workers, por eso esto solo aplica en prod.
ENV WEB_CONCURRENCY=4

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${WEB_CONCURRENCY}"]
