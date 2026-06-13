# pipeline/qa.py
"""
Q&A pipeline — retrieve chunks → format prompt → call Seed 2.0 → parse response.
"""
import json
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from rich.console import Console

import config

console = Console()


@dataclass
class QAResult:
    question: str
    answer: str
    cited_timestamps: List[float] = field(default_factory=list)
    keyframe_paths: List[str] = field(default_factory=list)
    confidence: float = 0.5
    retrieved_chunk_ids: List[str] = field(default_factory=list)


def parse_seed_response(raw: str) -> Dict[str, Any]:
    """
    Parse Seed 2.0 JSON response with multiple fallbacks:
    1. Try direct parse
    2. Strip markdown code fence, retry
    3. Find JSON object in text
    4. Return raw text as answer if all fail
    """
    defaults: Dict[str, Any] = {
        "answer": "",
        "cited_timestamps": [],
        "confidence": 0.5,
        "keyframe_paths": [],
    }

    def _try_parse(text: str) -> Optional[Dict]:
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return {**defaults, **data}
        except (json.JSONDecodeError, ValueError):
            pass
        return None

    # Thử parse trực tiếp
    result = _try_parse(raw)
    if result:
        return result

    # Xóa markdown code fence, thử lại
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", raw.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    result = _try_parse(cleaned)
    if result:
        return result

    # Tìm JSON object trong text
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        result = _try_parse(match.group())
        if result:
            return result

    # Fallback: dùng raw text làm answer
    console.print("[yellow]Không parse được JSON response, dùng raw text[/]")
    return {**defaults, "answer": raw[:500] if raw else "", "error": "parse_failed"}


def _build_qa_prompt(question: str, chunks: List[Dict[str, Any]]) -> str:
    """Build prompt for Seed 2.0 from question and retrieved chunks."""
    context_parts = []
    for chunk in chunks:
        so = chunk["seed_output"]
        product_names = ", ".join(p["name"] for p in so.get("products", []))
        context_parts.append(
            f"[{chunk['start_sec']:.0f}s-{chunk['end_sec']:.0f}s] "
            f"Transcript: {so.get('transcript', '')} | "
            f"Scene: {so.get('scene_description', '')} | "
            f"Products: {product_names}"
        )
    context = "\n".join(context_parts)
    return f"""Bạn là AI phân tích video thương mại điện tử. Dựa vào nội dung video sau, trả lời câu hỏi.

NỘI DUNG VIDEO:
{context}

CÂU HỎI: {question}

Trả lời bằng JSON:
{{
  "answer": "câu trả lời chi tiết",
  "cited_timestamps": [danh sách timestamps giây liên quan],
  "confidence": 0.0-1.0
}}"""


def _real_qa_answer(question: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Gọi Seed 2.0 text API với context từ chunks đã index để trả lời câu hỏi."""
    import json as _json
    from openai import OpenAI
    client = OpenAI(api_key=config.ARK_API_KEY, base_url=config.ARK_BASE_URL)

    prompt = _build_qa_prompt(question, chunks)
    defaults = {"answer": "", "cited_timestamps": [], "confidence": 0.5, "keyframe_paths": []}

    try:
        response = client.chat.completions.create(
            model=config.ARK_MODEL_ID,
            messages=[
                {
                    "role": "system",
                    "content": "Bạn là AI phân tích video thương mại điện tử. Trả lời ngắn gọn, chính xác bằng JSON.",
                },
                {"role": "user", "content": prompt},
            ],
        )
        raw = response.choices[0].message.content or ""
        parsed = parse_seed_response(raw)
        return {**defaults, **parsed}
    except Exception as e:
        console.print(f"[red]Q&A API lỗi: {e}[/]")
        return {**defaults, "answer": "Không thể trả lời — lỗi API."}


def _mock_qa_answer(question: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Mock Q&A — không gọi API, tìm câu trả lời dựa trên từ khóa trong mock data.
    """
    q_lower = question.lower()
    relevant_chunks = []
    keywords = q_lower.split()[:4]

    for chunk in chunks:
        so = chunk["seed_output"]
        transcript = so.get("transcript", "").lower()
        products_text = " ".join(p["name"] for p in so.get("products", [])).lower()
        if any(kw in transcript or kw in products_text for kw in keywords):
            relevant_chunks.append(chunk)

    if not relevant_chunks:
        relevant_chunks = chunks[:2]

    first = relevant_chunks[0]
    so = first["seed_output"]
    visible_products = [p["name"] for p in so.get("products", []) if p.get("visible_in_frame")]
    all_products = [p["name"] for p in so.get("products", [])]

    if any(kw in q_lower for kw in ["đầu tiên", "first", "demo", "sản phẩm"]):
        name = visible_products[0] if visible_products else (all_products[0] if all_products else "Áo thun trắng basic")
        answer = f"Sản phẩm được demo đầu tiên là '{name}'"
    elif any(kw in q_lower for kw in ["giá", "price", "bao nhiêu"]):
        prices = [(p["name"], p["price"]) for p in so.get("products", []) if p.get("price")]
        answer = f"Giá: {', '.join(f'{n}: {p:,.0f}đ' for n, p in prices)}" if prices else "Không tìm thấy thông tin giá"
    elif any(kw in q_lower for kw in ["compliance", "vi phạm", "chính hãng"]):
        answer = "Phát hiện vi phạm: host nói 'cam kết chính hãng' nhưng không show certificate"
    else:
        answer = so.get("transcript", "Không có thông tin")[:200]

    return {
        "answer": answer,
        "cited_timestamps": [float(c["start_sec"]) for c in relevant_chunks[:3]],
        "confidence": 0.8,
        "keyframe_paths": [
            kf for c in relevant_chunks[:2]
            for kf in c.get("keyframe_paths", [])[:1]
        ],
    }


def answer_question(
    question: str,
    chunks: List[Dict[str, Any]],
    video_id: str,
) -> QAResult:
    """
    Main Q&A flow:
    1. Hybrid search lấy top_k chunks liên quan
    2. Format prompt
    3. Gọi Seed 2.0 hoặc mock
    4. Parse response
    """
    console.print(f"[cyan]Q&A:[/] {question}")

    try:
        from pipeline.retriever import hybrid_search
        search_results = hybrid_search(question, video_id, top_k=config.TOP_K)
        chunk_map = {c["chunk_id"]: c for c in chunks}
        retrieved = [chunk_map[r.chunk_id] for r in search_results if r.chunk_id in chunk_map]
    except Exception:
        retrieved = []

    if not retrieved:
        retrieved = chunks[:config.TOP_K]

    if config.SEED_BACKEND == "mock":
        raw_response = _mock_qa_answer(question, retrieved)
        parsed = {
            "answer": "", "cited_timestamps": [], "confidence": 0.5, "keyframe_paths": [],
            **raw_response,
        }
    else:
        parsed = _real_qa_answer(question, retrieved)

    result = QAResult(
        question=question,
        answer=parsed.get("answer", ""),
        cited_timestamps=parsed.get("cited_timestamps", []),
        keyframe_paths=parsed.get("keyframe_paths", []),
        confidence=float(parsed.get("confidence", 0.5)),
        retrieved_chunk_ids=[c["chunk_id"] for c in retrieved],
    )
    answer_preview = result.answer[:80] + "..." if len(result.answer) > 80 else result.answer
    console.print(f"[green]Answer:[/] {answer_preview}")
    return result
