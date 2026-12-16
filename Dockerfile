FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache

WORKDIR /app

RUN groupadd -r appgroup && useradd -r -g appgroup appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-cache the embedding model so Kubernetes pods start without internet access
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"

COPY mcp_server.py rag_engine.py agent_app.py ./
RUN chown -R appuser:appgroup /app

USER appuser
EXPOSE 8000 8001

CMD ["uvicorn", "agent_app:app", "--host", "0.0.0.0", "--port", "8000"]
