"""
SKU Timeline — tổng hợp thời gian xuất hiện sản phẩm với dedup liên tiếp.
Cùng một SKU ở các chunk liên tiếp = 1 run, không phải N lần xuất hiện riêng biệt.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any

from rich.console import Console
from rich.table import Table

console = Console()


@dataclass
class SKUAppearance:
    sku_name: str
    occurrence_count: int = 0
    total_screen_time_sec: float = 0.0
    visible_screen_time_sec: float = 0.0
    mention_only_count: int = 0
    first_seen_sec: float = 0.0
    last_seen_sec: float = 0.0
    chunk_ids: List[str] = field(default_factory=list)


def _normalize_sku_name(name: str) -> str:
    """Chuẩn hóa tên SKU để so sánh."""
    return name.lower().strip()


def build_sku_timeline(chunks: List[Dict[str, Any]]) -> List[SKUAppearance]:
    """
    Xây dựng SKU timeline với dedup liên tiếp.
    Thuật toán: duyệt chunks đã sắp xếp, theo dõi các run đang hoạt động cho từng SKU.
    Một run kết thúc khi SKU không xuất hiện trong chunk tiếp theo.
    """
    sorted_chunks = sorted(chunks, key=lambda c: c["start_sec"])
    # Lưu trữ các run đang hoạt động: norm_name -> run data
    sku_runs: Dict[str, Dict[str, Any]] = {}
    completed: List[SKUAppearance] = []

    for chunk in sorted_chunks:
        so = chunk["seed_output"]
        products_in_chunk: Dict[str, Dict] = {}

        for product in so.get("products", []):
            norm = _normalize_sku_name(product.get("name", ""))
            if norm:
                products_in_chunk[norm] = product

        # Kết thúc run cho các SKU không xuất hiện trong chunk này
        ended = set(sku_runs.keys()) - set(products_in_chunk.keys())
        for norm in ended:
            run = sku_runs.pop(norm)
            completed.append(SKUAppearance(
                sku_name=run["sku_name"],
                occurrence_count=1,
                total_screen_time_sec=run["total_time"],
                visible_screen_time_sec=run["visible_time"],
                mention_only_count=run["mention_count"],
                first_seen_sec=run["first_seen_sec"],
                last_seen_sec=run["last_seen_sec"],
                chunk_ids=run["chunk_ids"],
            ))

        # Cập nhật hoặc bắt đầu run cho các SKU trong chunk này
        chunk_duration = chunk["end_sec"] - chunk["start_sec"]
        for norm, product in products_in_chunk.items():
            is_visible = bool(product.get("visible_in_frame", False))
            if norm not in sku_runs:
                # Bắt đầu run mới
                sku_runs[norm] = {
                    "sku_name": product["name"],
                    "first_seen_sec": float(chunk["start_sec"]),
                    "last_seen_sec": float(chunk["end_sec"]),
                    "total_time": chunk_duration,
                    "visible_time": chunk_duration if is_visible else 0.0,
                    "mention_count": 0 if is_visible else 1,
                    "chunk_ids": [chunk["chunk_id"]],
                }
            else:
                # Tiếp tục run hiện tại
                run = sku_runs[norm]
                run["last_seen_sec"] = float(chunk["end_sec"])
                run["total_time"] += chunk_duration
                if is_visible:
                    run["visible_time"] += chunk_duration
                else:
                    run["mention_count"] += 1
                run["chunk_ids"].append(chunk["chunk_id"])

    # Flush các run còn đang hoạt động
    for norm, run in sku_runs.items():
        completed.append(SKUAppearance(
            sku_name=run["sku_name"],
            occurrence_count=1,
            total_screen_time_sec=run["total_time"],
            visible_screen_time_sec=run["visible_time"],
            mention_only_count=run["mention_count"],
            first_seen_sec=run["first_seen_sec"],
            last_seen_sec=run["last_seen_sec"],
            chunk_ids=run["chunk_ids"],
        ))

    # Sắp xếp theo thời gian xuất hiện đầu tiên
    completed.sort(key=lambda x: x.first_seen_sec)
    _print_sku_timeline(completed)
    return completed


def _print_sku_timeline(timeline: List[SKUAppearance]) -> None:
    """In SKU timeline dưới dạng bảng đẹp."""
    table = Table(title="SKU Timeline")
    table.add_column("Sản phẩm", style="bold cyan")
    table.add_column("Xuất hiện đầu", style="green")
    table.add_column("Screen time (s)", style="yellow")
    table.add_column("Visible time (s)", style="blue")
    table.add_column("Mention only")
    for item in timeline:
        table.add_row(
            item.sku_name,
            f"{item.first_seen_sec:.0f}s",
            f"{item.total_screen_time_sec:.1f}",
            f"{item.visible_screen_time_sec:.1f}",
            str(item.mention_only_count),
        )
    console.print(table)
