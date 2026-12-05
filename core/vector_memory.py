"""Qdrant vector memory and cosine-similarity duplicate spam filter."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
from typing import Any
import uuid

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.http import models
import requests

DEFAULT_QDRANT_URL = "http://localhost:6333"
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_COLLECTION = "forgebench_tasks"
SIMILARITY_SPAM_THRESHOLD = 0.85


class VectorMemory:
    """Stores task embeddings in Qdrant and rejects semantic duplicates (>= 0.85)."""

    def __init__(
        self,
        url: str | None = None,
        local_path: Path | None = None,
        collection_name: str = DEFAULT_COLLECTION,
        vector_size: int = 768,
        ollama_url: str | None = None,
        embed_model: str = "nomic-embed-text",
    ) -> None:
        """Connect to live Qdrant HTTP or fall back to persisted local Qdrant."""
        self.url = (url or os.getenv("QDRANT_URL") or DEFAULT_QDRANT_URL).rstrip("/")
        repo_root = Path(__file__).resolve().parent.parent
        self.local_path = (local_path or repo_root / "Volumes" / "qdrant_local").resolve()
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.ollama_url = (ollama_url or os.getenv("OLLAMA_URL") or DEFAULT_OLLAMA_URL).rstrip("/")
        self.embed_model = embed_model
        self.backend = "qdrant_http"
        self.client = self._connect_client()
        self._ensure_collection()

    def _connect_client(self) -> QdrantClient:
        """Attempt HTTP connection to Qdrant and fall back to local disk persistence."""
        try:
            http_client = QdrantClient(url=self.url, timeout=2.0)
            http_client.get_collections()
            self.backend = "qdrant_http"
            return http_client
        except Exception:
            self.local_path.mkdir(parents=True, exist_ok=True)
            self.backend = "qdrant_local"
            return QdrantClient(path=str(self.local_path))

    def _ensure_collection(self) -> None:
        """Create the cosine-similarity Qdrant collection if it does not exist."""
        existing = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in existing:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=self.vector_size,
                    distance=models.Distance.COSINE,
                ),
            )

    def _deterministic_projection_embed(self, text: str) -> list[float]:
        """Generate a normalized n-gram projection vector when Ollama is offline."""
        vec = np.zeros(self.vector_size, dtype=np.float64)
        tokens = re.findall(r"[a-z0-9_]+", text.lower())
        if not tokens:
            vec[0] = 1.0
            return vec.tolist()

        features = list(tokens)
        for idx in range(len(tokens) - 1):
            features.append(f"{tokens[idx]}_{tokens[idx + 1]}")

        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=16).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.vector_size
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[bucket] += sign

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        else:
            vec[0] = 1.0
        return vec.tolist()

    def embed(self, text: str) -> list[float]:
        """Generate a normalized embedding via Ollama nomic-embed-text or deterministic fallback."""
        try:
            resp = requests.post(
                f"{self.ollama_url}/api/embeddings",
                json={"model": self.embed_model, "prompt": text},
                timeout=3,
            )
            if resp.status_code == 200:
                emb = resp.json().get("embedding")
                if isinstance(emb, list) and len(emb) == self.vector_size:
                    arr = np.asarray(emb, dtype=np.float64)
                    norm = float(np.linalg.norm(arr))
                    return (arr / norm).tolist() if norm > 0 else arr.tolist()
        except Exception:
            pass
        return self._deterministic_projection_embed(text)

    @staticmethod
    def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
        """Compute cosine similarity between two equal-length vectors."""
        a = np.asarray(vec_a, dtype=np.float64)
        b = np.asarray(vec_b, dtype=np.float64)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom == 0.0:
            return 0.0
        return float(np.dot(a, b) / denom)

    def check_novelty(
        self,
        task_text: str,
        threshold: float = SIMILARITY_SPAM_THRESHOLD,
    ) -> dict[str, Any]:
        """Check cosine similarity against stored tasks; flag >= 0.85 as SPAM_DUPLICATE."""
        query_vec = self.embed(task_text)
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vec,
            limit=3,
            with_payload=True,
        )
        points = response.points or []
        if not points:
            return {
                "is_duplicate": False,
                "status": "NOVEL",
                "max_similarity": 0.0,
                "matched_task_id": None,
                "backend": self.backend,
            }

        top = points[0]
        max_sim = float(top.score)
        matched_id = (top.payload or {}).get("task_id")
        is_dup = max_sim >= threshold
        return {
            "is_duplicate": is_dup,
            "status": "SPAM_DUPLICATE" if is_dup else "NOVEL",
            "max_similarity": round(max_sim, 4),
            "matched_task_id": matched_id,
            "backend": self.backend,
        }

    def upsert_task(
        self,
        task_id: str,
        task_text: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Persist a verified task embedding and payload into Qdrant."""
        point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, task_id))
        vector = self.embed(task_text)
        payload = {"task_id": task_id, "task_text": task_text, **(metadata or {})}
        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                models.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            ],
        )
        return point_id

    def count_tasks(self) -> int:
        """Return total number of stored task vectors in the collection."""
        return int(self.client.count(collection_name=self.collection_name).count)
