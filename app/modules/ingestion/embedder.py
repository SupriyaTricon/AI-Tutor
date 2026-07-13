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
from typing import cast

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


# Load the model once at module import time and reuse it
_model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")


async def embed_chunks(texts: list[str]) -> list[list[float]]:
    """
    Generate normalised embeddings for a list of text strings.

    Runs in a thread pool to avoid blocking the event loop during
    CPU-bound inference.

    Args:
        texts: list of strings to embed (chunk texts or query strings)

    Returns:
        list of 384-dimensional float vectors
    """
    if not texts:
        return []

    # Run the model encoding in a separate thread to avoid blocking the asyncio event loop
    embeddings = await asyncio.to_thread(
        _model.encode, texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
    )

    # Convert numpy array to list of lists
    return cast(list[list[float]], embeddings.tolist())
