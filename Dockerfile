FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/app/.cache

WORKDIR /app

RUN groupadd -r appgroup && useradd -r -g appgroup appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN python -c "from fastembed import TextEmbedding; list(TextEmbedding('BAAI/bge-small-en-v1.5').embed(['warmup']))"

COPY mcp_server.py rag_engine.py agent_app.py ./
RUN chown -R appuser:appgroup /app

USER appuser
EXPOSE 8000 8001

CMD ["uvicorn", "agent_app:app", "--host", "0.0.0.0", "--port", "8000"]
