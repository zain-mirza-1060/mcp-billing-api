FROM python:3.10-slim

WORKDIR /app

ARG CN_API_TOKEN
ENV CN_API_TOKEN=$CN_API_TOKEN

RUN apt-get update && apt-get install -y \
    build-essential gcc libpq-dev postgresql-client git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir pgeocode==0.4.1

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "python3 migrations/migration_manager.py && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
