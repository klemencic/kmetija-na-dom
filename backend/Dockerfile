# Gradi se iz korena repozitorija: docker build -f backend/Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIR=/app/frontend \
    SLIKE_DIR=/app/slike \
    PORT=5000

WORKDIR /app/backend

# python #
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# koda in predloge (Flask izrisuje Jinja predloge iz frontend/) #
COPY backend/ .
COPY frontend/ /app/frontend/

EXPOSE 5000

# en proces (db.create_all ob zagonu ni varen za več vzporednih procesov), več niti #
CMD gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --access-logfile - "app:create_app()"
