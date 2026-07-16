FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    API_BASE_URL=http://127.0.0.1:8000 \
    PORT=8000

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Seed demo data at image build so free-tier boots faster.
# Runtime seed is still run by start command for redeploys.
RUN python scripts/seed.py || true

EXPOSE 8000 8501

# Render injects $PORT. Local docker defaults to 8000.
CMD ["sh", "-c", "python scripts/seed.py && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
