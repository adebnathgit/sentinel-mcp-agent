import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

RUNBOOKS = [
    {
        "id": "RB-001",
        "text": "Runbook RB-001 (payment-gateway): If error_rate exceeds 2% after deployment, verify Redis connection pool saturation and execute rollback to previous stable tag via ArgoCD.",
    },
    {
        "id": "RB-002",
        "text": "Runbook RB-002 (auth-service): Token validation latency spikes require rotating JWKS cache keys and scaling replica count from 3 to 6.",
    },
    {
        "id": "RB-003",
        "text": "Policy RB-003: Any Tier-0 or Tier-1 incident requires notifying the registered service owner and attaching the active commit hash before remediation.",
    },
]

class RunbookRAG:
    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        self.encoder = SentenceTransformer(model_name)
        embeddings = self.encoder.encode([d["text"] for d in RUNBOOKS], normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(embeddings.shape[1])
        self.index.add(np.array(embeddings, dtype=np.float32))

    def search(self, query: str, top_k: int = 2) -> list[dict]:
        q_vec = self.encoder.encode([query], normalize_embeddings=True)
        scores, indices = self.index.search(np.array(q_vec, dtype=np.float32), top_k)
        return [
            {**RUNBOOKS[idx], "score": round(float(score), 4)}
            for score, idx in zip(scores[0], indices[0])
            if idx != -1 and score > 0.35
        ]
