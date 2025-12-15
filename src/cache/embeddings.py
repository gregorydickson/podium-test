"""Embedding service for semantic similarity."""

import numpy as np
from openai import AsyncOpenAI

from src.config import settings


class EmbeddingService:
    """Generate embeddings using OpenAI API."""

    def __init__(self) -> None:
        """Initialize the embedding service."""
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def embed(self, text: str) -> list[float]:
        """Generate embedding vector for text.

        Args:
            text: Input text to embed

        Returns:
            1536-dimensional embedding vector
        """
        response = await self.client.embeddings.create(
            model="text-embedding-3-small",
            input=text,
        )
        return response.data[0].embedding

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between two vectors.

        Args:
            a: First vector
            b: Second vector

        Returns:
            Cosine similarity score between -1.0 and 1.0
        """
        # Convert to numpy arrays for efficient computation
        vec_a = np.array(a)
        vec_b = np.array(b)

        # Compute cosine similarity
        dot_product = np.dot(vec_a, vec_b)
        norm_a = np.linalg.norm(vec_a)
        norm_b = np.linalg.norm(vec_b)

        # Handle zero vectors
        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(dot_product / (norm_a * norm_b))
