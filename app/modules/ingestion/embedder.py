"""
Embedder — generates vector embeddings using BAAI/bge-small-en-v1.5.

Model: BAAI/bge-small-en-v1.5
Dimensions: 384
Normalised: yes (cosine similarity = dot product)

The model is loaded once at module import time and reused across requests.
It is also imported by M3 retrieval to ensure query and chunk embeddings
share the same model instance.
"""
import asyncio
import logging

logger = logging.getLogger(__name__)

# TODO: load the model at startup
# _model = SentenceTransformer("BAAI/bge-small-en-v1.5")


async def embed_chunks(texts: list[str]) -> list[list[float]]:
    """
    Generate normalised embeddings for a list of text strings.

    Runs in a thread pool to avoid blocking the event loop during
    CPU-bound inference.

    Args:
        texts: list of strings to embed (chunk texts or query strings)

    Returns:
        list of 384-dimensional float vectors

    TODO: call _model.encode() in asyncio.to_thread()
    TODO: batch_size=32, normalize_embeddings=True
    TODO: return as list[list[float]]
    """
    raise NotImplementedError
