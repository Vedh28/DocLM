from __future__ import annotations

import logging
from app.core.config import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    def __init__(self) -> None:
        self._embedder = None
        
        # Initialize the appropriate embedder based on available keys
        if settings.openai_api_key:
            try:
                from langchain_openai import OpenAIEmbeddings
                self._embedder = OpenAIEmbeddings(
                    api_key=settings.openai_api_key, 
                    model="text-embedding-3-small"
                )
                logger.info("Initialized OpenAI embeddings")
            except Exception as e:
                logger.error(f"Failed to init OpenAI embeddings: {e}")
                
        if self._embedder is None and settings.gemini_api_key:
            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings
                self._embedder = GoogleGenerativeAIEmbeddings(
                    google_api_key=settings.gemini_api_key, 
                    model="models/gemini-embedding-001"
                )
                logger.info("Initialized Gemini embeddings")
            except Exception as e:
                logger.error(f"Failed to init Gemini embeddings: {e}")
                
        if self._embedder is None:
            logger.warning("No embedding provider configured. Semantic search will fail.")

    def embed(self, text: str) -> list[float]:
        if not self._embedder:
            return [0.0] * 384  # Fallback zero vector
        return self._embedder.embed_query(text)

