FROM python:3.12-slim

WORKDIR /app

# Install deps
COPY pyproject.toml .
RUN pip install --no-cache-dir .

# Copy app code
COPY alembic.ini .
COPY alembic/ alembic/
COPY src/ src/

# Re-install with source (editable-like)
RUN pip install --no-cache-dir -e .

EXPOSE 8000

CMD ["uvicorn", "agentbus.main:app", "--host", "0.0.0.0", "--port", "8000"]
