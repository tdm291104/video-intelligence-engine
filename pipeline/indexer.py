"""
Indexer — gọi Seed 2.0 để trích xuất dữ liệu đa phương thức, lưu vào ChromaDB + BM25.
Khi SEED_BACKEND=mock, tải từ fixture thay vì gọi API thật.
"""
import json
import pickle
import re
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

from rich.console import Console
from rich.progress import track

import config

console = Console()

# Cache trong bộ nhớ: video_id -> list of chunks
_INDEX_CACHE: Dict[str, List[Dict[str, Any]]] = {}

_SEED_OUTPUT_DEFAULTS: Dict[str, Any] = {
    "transcript": "",
    "transcript_en": "",
    "language": "vi",
    "scene_description": "",
    "products": [],
    "on_screen_text": [],
    "audio_events": [],
    "energy_level": 5,
    "emotion": "calm",
    "host_claims": [],
    "compliance_flags": [],
}


def _empty_seed_output() -> Dict[str, Any]:
    """Trả về seed_output rỗng với tất cả defaults."""
    return dict(_SEED_OUTPUT_DEFAULTS)


_VALID_EMOTIONS = ("excited", "calm", "urgent", "playful")


def _normalize_emotion(value: Any) -> str:
    """
    Chuẩn hoá `emotion` về đúng 1 giá trị enum (excited|calm|urgent|playful).
    Seed 2.0 đôi khi trả nhiều giá trị cách nhau bởi dấu phẩy/gạch dọc/gạch dưới
    hoặc khoảng trắng (vd "excited, friendly", "urgent|excited",
    "enthusiastic_calm") — lấy token đầu tiên khớp với enum, mặc định "calm".
    """
    text = str(value).lower()
    for token in re.split(r"[,|_\s/]+", text):
        if token in _VALID_EMOTIONS:
            return token
    return "calm"


def _parse_api_response(raw: str) -> Dict[str, Any]:
    """
    Parse JSON response từ Seed 2.0 với 3 fallback levels:
    1. Parse trực tiếp
    2. Strip markdown fence rồi parse
    3. Tìm JSON object trong text
    Nếu tất cả fail → trả về _empty_seed_output().
    """
    def _try(text: str) -> Optional[Dict[str, Any]]:
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                merged = {**_SEED_OUTPUT_DEFAULTS, **data}
                merged["emotion"] = _normalize_emotion(merged.get("emotion", "calm"))
                return merged
        except (json.JSONDecodeError, ValueError):
            pass
        return None

    result = _try(raw)
    if result:
        return result

    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", raw.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    result = _try(cleaned)
    if result:
        return result

    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        result = _try(match.group())
        if result:
            return result

    console.print("[yellow]Không parse được response từ Seed API — dùng empty output[/]")
    return _empty_seed_output()


def _call_seed_api(chunk_path: str) -> Dict[str, Any]:
    """
    Gọi BytePlus ModelArk Seed 2.0 để phân tích một chunk video.

    Input:  đường dẫn file .mp4 (~30s)
    Output: seed_output dict với transcript, products, energy_level...
    Retry:  tối đa 3 lần, backoff 2s/4s/8s
    """
    import base64
    path = Path(chunk_path)
    if not path.exists():
        raise FileNotFoundError(f"Chunk video không tồn tại: {chunk_path}")

    console.print(f"[dim]  Đọc chunk: {path.name} ({path.stat().st_size / 1024:.0f}KB)[/]")

    with open(path, "rb") as f:
        video_b64 = base64.b64encode(f.read()).decode("utf-8")

    from openai import OpenAI
    client = OpenAI(api_key=config.ARK_API_KEY, base_url=config.ARK_BASE_URL)

    prompt = (
        "Phân tích đoạn video thương mại điện tử này và trả về JSON hợp lệ "
        "(không có markdown fence, không có text giải thích):\n"
        '{\n'
        '  "transcript": "lời thoại nguyên gốc",\n'
        '  "transcript_en": "English translation",\n'
        '  "language": "vi|th|id|en|mixed",\n'
        '  "scene_description": "mô tả hình ảnh chi tiết",\n'
        '  "products": [{"name":"","action":"demo|mention|price_shown|compare|certificate_shown","price":null,"visible_in_frame":true,"confidence":0.9}],\n'
        '  "on_screen_text": [{"text":"","category":"promotion|price|countdown|certificate|disclaimer"}],\n'
        '  "audio_events": [{"event":"countdown|order_sound|applause|host_peak|chat_cheer","offset_sec":0.0}],\n'
        '  "energy_level": 7,\n'
        '  "emotion": "excited|calm|urgent|playful",\n'
        '  "host_claims": ["claim có thể verify"],\n'
        '  "compliance_flags": ["possible_unverified_claim"]\n'
        '}\n'
        "Nếu không có products/on_screen_text/audio_events/host_claims/compliance_flags thì để [].\n"
        "energy_level từ 1-10. language: vi/th/id/en/mixed.\n"
        "QUAN TRỌNG: transcript, scene_description, host_claims, on_screen_text "
        "và compliance_flags PHẢI dùng CÙNG ngôn ngữ với lời thoại gốc trong video "
        "(trường 'language'), KHÔNG dịch sang tiếng Anh. Chỉ transcript_en được dịch sang tiếng Anh."
    )

    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model=config.ARK_MODEL_ID,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Bạn là AI chuyên phân tích video thương mại điện tử Đông Nam Á. "
                            "Luôn trả về JSON hợp lệ, không có markdown fence hay text giải thích."
                        ),
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "video_url",
                                "video_url": {"url": f"data:video/mp4;base64,{video_b64}"},
                            },
                            {"type": "text", "text": prompt},
                        ],
                    },
                ],
            )
            raw = response.choices[0].message.content or ""
            return _parse_api_response(raw)

        except Exception as e:
            if attempt == 2:
                console.print(f"[red]Seed API thất bại sau 3 lần thử: {e}[/]")
                return _empty_seed_output()
            wait = 2 ** (attempt + 1)
            console.print(
                f"[yellow]Seed API lỗi (lần {attempt + 1}/3): {type(e).__name__}. "
                f"Thử lại sau {wait}s[/]"
            )
            time.sleep(wait)

    return _empty_seed_output()


def _normalize_product_names(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Normalize tên sản phẩm nhất quán across chunks dùng majority vote.
    Seed 2.0 đôi khi extract sai brand name ở một vài chunk — lấy tên
    xuất hiện nhiều nhất (per product type) làm chuẩn.
    """
    from collections import Counter
    import difflib

    # Thu thập tất cả product names
    all_names = [
        p["name"] for c in chunks
        for p in c["seed_output"].get("products", [])
        if p.get("name")
    ]
    if not all_names:
        return chunks

    # Group tên gần giống nhau (similarity > 0.6) → chọn tên phổ biến nhất trong group
    groups: List[List[str]] = []
    for name in all_names:
        matched = False
        for group in groups:
            if difflib.SequenceMatcher(None, name.lower(), group[0].lower()).ratio() > 0.6:
                group.append(name)
                matched = True
                break
        if not matched:
            groups.append([name])

    # Canonical name = tên xuất hiện nhiều nhất trong group
    canonical: Dict[str, str] = {}
    for group in groups:
        most_common = Counter(group).most_common(1)[0][0]
        for name in group:
            if name != most_common:
                canonical[name] = most_common
                console.print(f"[dim]  Normalize: '{name}' → '{most_common}'[/]")

    if not canonical:
        return chunks

    # Apply normalization
    for chunk in chunks:
        for product in chunk["seed_output"].get("products", []):
            if product.get("name") in canonical:
                product["name"] = canonical[product["name"]]
    return chunks


def _dedup_products(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Loại bỏ product trùng lặp trong cùng một chunk (same name + action)."""
    for chunk in chunks:
        products = chunk["seed_output"].get("products", [])
        seen: set = set()
        deduped = []
        for p in products:
            action = p.get("action", "")
            if isinstance(action, list):
                action = ",".join(action)
            key = (p.get("name", ""), action)
            if key not in seen:
                seen.add(key)
                deduped.append(p)
        chunk["seed_output"]["products"] = deduped
    return chunks


def _build_bm25_document(seed_output: Dict[str, Any]) -> str:
    """Tạo văn bản BM25 từ các trường trong seed_output."""
    parts = [
        seed_output.get("transcript", ""),
        seed_output.get("scene_description", ""),
        " ".join(p.get("name", "") for p in seed_output.get("products", [])),
        " ".join(t.get("text", "") for t in seed_output.get("on_screen_text", [])),
    ]
    return " ".join(filter(None, parts))


def _tokenize_vi(text: str) -> List[str]:
    """Tokenize tiếng Việt dùng underthesea, fallback về split thường."""
    try:
        from underthesea import word_tokenize
        return word_tokenize(text, format="text").split()
    except Exception:
        return text.lower().split()


def _store_in_chroma(chunks: List[Dict[str, Any]], video_id: str) -> None:
    """Lưu chunks vào ChromaDB với embedding sentence-transformer."""
    try:
        import chromadb
        from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
        client = chromadb.PersistentClient(path=config.CHROMA_PATH)
        emb_fn = SentenceTransformerEmbeddingFunction(
            model_name="intfloat/multilingual-e5-small"
        )
        collection = client.get_or_create_collection(
            name="bxt4_chunks",
            embedding_function=emb_fn,
            metadata={"hnsw:space": "cosine"},
        )
        documents, ids, metadatas = [], [], []
        for chunk in chunks:
            so = chunk["seed_output"]
            doc = f"{so.get('transcript', '')} {so.get('transcript_en', '')} {so.get('scene_description', '')}"
            documents.append(doc)
            ids.append(chunk["chunk_id"])
            metadatas.append({
                "video_id": video_id,
                "start_sec": float(chunk["start_sec"]),
                "end_sec": float(chunk["end_sec"]),
                "energy_level": int(so.get("energy_level", 5)),
                "emotion": str(so.get("emotion", "calm")),
                "language": str(so.get("language", "vi")),
            })
        collection.upsert(documents=documents, ids=ids, metadatas=metadatas)
        console.print(f"[green]Đã lưu {len(documents)} chunks vào ChromaDB[/]")
    except Exception as e:
        console.print(f"[yellow]ChromaDB store thất bại: {e}[/]")


def _build_and_save_bm25(chunks: List[Dict[str, Any]], video_id: str) -> None:
    """Xây dựng BM25 index và lưu ra file pickle."""
    try:
        from rank_bm25 import BM25Okapi
        tokenized_corpus = [
            _tokenize_vi(_build_bm25_document(c["seed_output"])) for c in chunks
        ]
        bm25 = BM25Okapi(tokenized_corpus)
        bm25_path = Path(config.CHROMA_PATH) / f"bm25_{video_id}.pkl"
        bm25_path.parent.mkdir(parents=True, exist_ok=True)
        with open(bm25_path, "wb") as f:
            pickle.dump({"bm25": bm25, "chunk_ids": [c["chunk_id"] for c in chunks]}, f)
        console.print(f"[green]Đã lưu BM25 index: {bm25_path}[/]")
    except Exception as e:
        console.print(f"[yellow]BM25 index thất bại: {e}[/]")


def index_video(
    video_path: str,
    video_id: str,
    chunks: Optional[List[Dict[str, Any]]] = None,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    """
    Pipeline chính:
    1. Tải chunks (từ chunker hoặc mock fixture)
    2. Gọi Seed 2.0 (hoặc mock) để lấy seed_output
    3. Lưu vào ChromaDB và BM25 index
    """
    console.print(f"[bold cyan]Đang index video:[/] {video_id} | backend: {config.SEED_BACKEND}")

    if config.SEED_BACKEND == "mock" or dry_run:
        from tests.fixtures.mock_responses import get_mock_chunks_for_video, MOCK_CHUNKS
        indexed_chunks = get_mock_chunks_for_video(video_id)
        if not indexed_chunks:
            # Fallback: dùng toàn bộ MOCK_CHUNKS với video_id được override
            indexed_chunks = [dict(c) for c in MOCK_CHUNKS]
            for c in indexed_chunks:
                c["video_id"] = video_id
        console.print(f"[green]Đã tải {len(indexed_chunks)} mock chunks[/]")
    else:
        if chunks is None:
            raise ValueError("Cần truyền chunks khi không dùng mock backend")
        indexed_chunks = []
        for chunk in track(chunks, description="Đang gọi Seed 2.0..."):
            console.print(
                f"[dim]  → {chunk['chunk_id']} "
                f"({chunk['start_sec']:.0f}s-{chunk['end_sec']:.0f}s)[/]"
            )
            seed_out = _call_seed_api(chunk["chunk_path"])
            indexed_chunks.append({**chunk, "seed_output": seed_out})
        console.print(f"[green]Đã gọi Seed 2.0 cho {len(indexed_chunks)} chunks[/]")
        indexed_chunks = _normalize_product_names(indexed_chunks)
        indexed_chunks = _dedup_products(indexed_chunks)

    if not dry_run:
        _store_in_chroma(indexed_chunks, video_id)
        _build_and_save_bm25(indexed_chunks, video_id)
        # Persist chunks to disk so query/compliance commands can reload in new processes
        index_path = Path(config.CHROMA_PATH) / f"index_{video_id}.json"
        index_path.parent.mkdir(parents=True, exist_ok=True)
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(indexed_chunks, f, ensure_ascii=False)
        console.print(f"[green]Đã lưu index JSON: {index_path}[/]")

    _INDEX_CACHE[video_id] = indexed_chunks
    console.print(f"[bold green]Hoàn thành index {len(indexed_chunks)} chunks cho {video_id}[/]")
    return indexed_chunks


def load_index(video_id: str) -> List[Dict[str, Any]]:
    """Tải dữ liệu đã index từ cache bộ nhớ, disk, hoặc mock fixture."""
    if video_id in _INDEX_CACHE:
        return _INDEX_CACHE[video_id]

    # Load from disk (written by index_video in real mode)
    index_path = Path(config.CHROMA_PATH) / f"index_{video_id}.json"
    if index_path.exists():
        with open(index_path, encoding="utf-8") as f:
            chunks = json.load(f)
        _INDEX_CACHE[video_id] = chunks
        console.print(f"[green]Loaded index từ disk: {index_path} ({len(chunks)} chunks)[/]")
        return chunks

    # Mock fallback
    from tests.fixtures.mock_responses import get_mock_chunks_for_video, MOCK_CHUNKS
    chunks = get_mock_chunks_for_video(video_id)
    if not chunks and config.SEED_BACKEND == "mock":
        chunks = [dict(c) for c in MOCK_CHUNKS]
        for c in chunks:
            c["video_id"] = video_id
    if chunks:
        _INDEX_CACHE[video_id] = chunks
        return chunks

    raise KeyError(f"Không tìm thấy index cho video: {video_id}")
