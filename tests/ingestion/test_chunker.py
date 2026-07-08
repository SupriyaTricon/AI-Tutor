"""Tests for the text chunker (M1)."""

from app.modules.ingestion.chunker import chunk_text
from app.modules.ingestion.schemas import Chunk


class TestChunkText:
    def test_basic_chunking(self) -> None:
        text = "word " * 600  # 600 words, split with CHUNK_SIZE=500, CHUNK_OVERLAP=50
        page_metadata = [{"page": 1, "section": "Introduction"}]
        chunks = chunk_text(text, page_metadata)

        assert len(chunks) == 2
        assert isinstance(chunks[0], Chunk)
        assert chunks[0].metadata.page_number == 1
        assert chunks[0].metadata.section_title == "Introduction"
        assert chunks[0].metadata.chunk_index == 0
        assert chunks[1].metadata.chunk_index == 1

    def test_overlap_is_applied(self) -> None:
        # Create a text with distinct words: "word1 word2 ... word600"
        words = [f"w{i}" for i in range(1, 601)]
        text = " ".join(words)
        page_metadata = [{"page": 1, "section": "Sec1"}]
        chunks = chunk_text(text, page_metadata)

        assert len(chunks) == 2
        # Overlap is 50 words: chunk 0 has 500 words,
        # chunk 1 has last 150 words (starting from w451 to w600)
        c0_words = chunks[0].text.split()
        c1_words = chunks[1].text.split()

        assert len(c0_words) == 500
        # The overlapping words should match
        overlap_words = c0_words[-50:]
        assert c1_words[:50] == overlap_words

    def test_section_metadata_preserved(self) -> None:
        # 2 pages separated by \f
        text = ("pageone " * 10) + "\f" + ("pagetwo " * 10)
        page_metadata = [{"page": 1, "section": "Intro"}, {"page": 2, "section": "Chapter 1"}]
        chunks = chunk_text(text, page_metadata)

        assert len(chunks) == 2
        assert chunks[0].metadata.page_number == 1
        assert chunks[0].metadata.section_title == "Intro"
        assert chunks[1].metadata.page_number == 2
        assert chunks[1].metadata.section_title == "Chapter 1"

    def test_empty_text_returns_empty_list(self) -> None:
        chunks = chunk_text("", [])
        assert chunks == []
