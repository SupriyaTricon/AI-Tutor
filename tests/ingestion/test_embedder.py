import math

import pytest

from app.modules.ingestion.embedder import embed_chunks


@pytest.mark.asyncio
async def test_embed_chunks_success() -> None:
    texts = ["What is a vector embedding?", "FastAPI is a modern web framework."]
    embeddings = await embed_chunks(texts)

    assert len(embeddings) == 2
    for vec in embeddings:
        assert len(vec) == 384
        # Verify vector is normalized: sum of squares is close to 1.0
        sum_of_squares = sum(x * x for x in vec)
        assert math.isclose(sum_of_squares, 1.0, rel_tol=1e-4)


@pytest.mark.asyncio
async def test_embed_chunks_empty() -> None:
    embeddings = await embed_chunks([])
    assert embeddings == []
