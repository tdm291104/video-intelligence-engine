# pipeline/retriever.py
"""
Retriever — Hybrid search: BM25 (tiếng Việt) + ChromaDB vector, merged via RRF.
"""
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Dict, Any

from rich.console import Console

import config

console = Console()

# Module-level cache — load model một lần, dùng lại cho mọi query
_CHROMA_CLIENT = None
_EMBEDDING_FN = None


def _get_chroma_collection():
    global _CHROMA_CLIENT, _EMBEDDING_FN
    if _CHROMA_CLIENT is None:
        import chromadb
        from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
        console.print("[dim]Loading embedding model...[/]")
        _EMBEDDING_FN = SentenceTransformerEmbeddingFunction(
            model_name="intfloat/multilingual-e5-small"
        )
        _CHROMA_CLIENT = chromadb.PersistentClient(path=config.CHROMA_PATH)
    return _CHROMA_CLIENT.get_collection("bxt4_chunks", embedding_function=_EMBEDDING_FN)


@dataclass
class SearchResult:
    chunk_id: str
    score: float
    chunk_data: Optional[Dict[str, Any]] = None


def rrf_merge(
    list_a: List[SearchResult],
    list_b: List[SearchResult],
    k: int = None,
    weight_a: float = None,
    weight_b: float = None,
) -> List[SearchResult]:
    """
    Reciprocal Rank Fusion: score = Σ weight_i / (k + rank_i)
    Gộp hai danh sách xếp hạng, trả về danh sách sắp xếp theo điểm RRF.
    """
    k = k if k is not None else config.RRF_K
    weight_a = weight_a if weight_a is not None else config.BM25_WEIGHT
    weight_b = weight_b if weight_b is not None else config.VECTOR_WEIGHT

    scores: Dict[str, float] = {}
    for rank, result in enumerate(list_a):
        scores[result.chunk_id] = scores.get(result.chunk_id, 0.0) + weight_a / (k + rank + 1)
    for rank, result in enumerate(list_b):
        scores[result.chunk_id] = scores.get(result.chunk_id, 0.0) + weight_b / (k + rank + 1)

    sorted_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)
    return [SearchResult(chunk_id=cid, score=scores[cid]) for cid in sorted_ids]


def _tokenize_vi(text: str) -> List[str]:
    """Tokenize văn bản tiếng Việt dùng underthesea."""
    try:
        from underthesea import word_tokenize
        return word_tokenize(text, format="text").split()
    except Exception:
        return text.lower().split()


def _bm25_search(query: str, video_id: str, top_n: int = 20) -> List[SearchResult]:
    """BM25 search với tokenizer tiếng Việt từ underthesea."""
    bm25_path = Path(config.CHROMA_PATH) / f"bm25_{video_id}.pkl"
    if not bm25_path.exists():
        console.print(f"[yellow]BM25 index chưa có cho {video_id}, skip BM25[/]")
        return []
    with open(bm25_path, "rb") as f:
        data = pickle.load(f)

    bm25 = data["bm25"]
    chunk_ids = data["chunk_ids"]
    tokenized_query = _tokenize_vi(query)
    scores = bm25.get_scores(tokenized_query)
    ranked = sorted(zip(chunk_ids, scores), key=lambda x: x[1], reverse=True)
    return [SearchResult(cid, float(score)) for cid, score in ranked[:top_n] if score > 0]


def _vector_search(query: str, video_id: str, top_n: int = 20) -> List[SearchResult]:
    """ChromaDB vector search lọc theo video_id."""
    try:
        collection = _get_chroma_collection()
        count = collection.count()
        if count == 0:
            return []
        results = collection.query(
            query_texts=[query],
            n_results=min(top_n, count),
            where={"video_id": video_id},
        )
        ids = results["ids"][0]
        distances = results["distances"][0]
        return [SearchResult(cid, 1.0 - dist) for cid, dist in zip(ids, distances)]
    except Exception as e:
        console.print(f"[yellow]Vector search lỗi: {e}[/]")
        return []


def hybrid_search(
    query: str,
    video_id: str,
    top_k: int = None,
) -> List[SearchResult]:
    """
    Hybrid search: BM25 + ChromaDB → RRF merge → top_k kết quả.
    Bổ sung chunk_data từ index cache.
    """
    top_k = top_k if top_k is not None else config.TOP_K
    console.print(f"[cyan]Tìm kiếm:[/] '{query}' trong {video_id}")

    bm25_results = _bm25_search(query, video_id, top_k * 4)
    vec_results = _vector_search(query, video_id, top_k * 4)
    merged = rrf_merge(bm25_results, vec_results)[:top_k]

    try:
        from pipeline.indexer import load_index
        all_chunks = {c["chunk_id"]: c for c in load_index(video_id)}
        for r in merged:
            r.chunk_data = all_chunks.get(r.chunk_id)
    except Exception:
        pass

    console.print(f"[green]Tìm thấy {len(merged)} kết quả[/]")
    return merged
