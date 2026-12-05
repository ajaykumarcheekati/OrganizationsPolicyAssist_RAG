
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements-linux.txt /app/requirements-linux.txt

RUN pip install --no-cache-dir \
    -r requirements-linux.txt

COPY backend/app /app/backend/app

WORKDIR /app/backend

EXPOSE 8000 8001
