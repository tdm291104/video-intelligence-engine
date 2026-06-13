import pytest
from pipeline.retriever import hybrid_search, rrf_merge, SearchResult


def test_rrf_merge_basic():
    """RRF must score higher for items appearing in both result lists."""
    bm25_results = [SearchResult("a", 0.9), SearchResult("b", 0.7), SearchResult("c", 0.5)]
    vec_results = [SearchResult("b", 0.95), SearchResult("a", 0.8), SearchResult("d", 0.6)]
    merged = rrf_merge(bm25_results, vec_results, k=60)
    top_ids = [r.chunk_id for r in merged[:2]]
    assert set(top_ids) == {"a", "b"}


def test_rrf_merge_unique_ids():
    """Merged result must have unique chunk_ids."""
    bm25 = [SearchResult("x", 0.8), SearchResult("y", 0.6)]
    vec = [SearchResult("x", 0.9), SearchResult("z", 0.7)]
    merged = rrf_merge(bm25, vec)
    ids = [r.chunk_id for r in merged]
    assert len(ids) == len(set(ids))


def test_hybrid_search_returns_chunks(monkeypatch):
    """hybrid_search must return list of SearchResult with score > 0."""
    from tests.fixtures.mock_responses import MOCK_CHUNKS
    monkeypatch.setattr("pipeline.retriever._bm25_search", lambda q, vid, n: [
        SearchResult(MOCK_CHUNKS[0]["chunk_id"], 0.9),
        SearchResult(MOCK_CHUNKS[1]["chunk_id"], 0.7),
    ])
    monkeypatch.setattr("pipeline.retriever._vector_search", lambda q, vid, n: [
        SearchResult(MOCK_CHUNKS[1]["chunk_id"], 0.85),
        SearchResult(MOCK_CHUNKS[2]["chunk_id"], 0.65),
    ])
    results = hybrid_search("áo thun trắng", "vid001", top_k=3)
    assert len(results) <= 3
    assert all(r.score > 0 for r in results)
    assert all(hasattr(r, "chunk_id") for r in results)


def test_hybrid_search_vietnamese_query(monkeypatch):
    """Vietnamese query must be passed through correctly to BM25."""
    called_with = []
    def fake_bm25(query, vid, n):
        called_with.append(query)
        return [SearchResult("vid001_chunk_0001", 0.8)]
    monkeypatch.setattr("pipeline.retriever._bm25_search", fake_bm25)
    monkeypatch.setattr("pipeline.retriever._vector_search", lambda q, v, n: [])
    hybrid_search("cam kết chính hãng", "vid001")
    assert called_with[0] == "cam kết chính hãng"


def test_rrf_merge_empty_lists():
    """RRF with one empty list should return results from the other."""
    bm25 = [SearchResult("a", 0.9), SearchResult("b", 0.7)]
    merged = rrf_merge(bm25, [])
    assert len(merged) == 2
    assert merged[0].chunk_id == "a"
