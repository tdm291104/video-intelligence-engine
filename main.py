"""
BX-T4 Video Intelligence Engine — CLI.
Commands: index | query | compliance
"""
import json
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel

import config

console = Console()


def _banner():
    console.print(Panel(
        f"[bold cyan]BX-T4 Video Intelligence Engine[/]\n"
        f"Backend: [yellow]{config.SEED_BACKEND}[/] | "
        f"ChromaDB: [green]{config.CHROMA_PATH}[/]",
        title="BX-T4",
    ))


@click.group()
def cli():
    """BX-T4 — Phân tích video thương mại điện tử Đông Nam Á."""
    _banner()


@cli.command()
@click.argument("video_path")
@click.option("--video-id", default=None, help="Video ID (mặc định: tên file)")
def index(video_path: str, video_id: str):
    """Index một video: chunking → Seed 2.0 → ChromaDB + BM25."""
    video_id = video_id or Path(video_path).stem
    console.print(f"[bold]Bắt đầu index:[/] {video_path} → {video_id}")

    from pipeline.chunker import split_into_chunks
    from pipeline.indexer import index_video

    use_mock = (config.SEED_BACKEND == "mock")
    video_exists = Path(video_path).exists()
    # chunker dry_run=False khi file video tồn tại, True khi không có file thật
    chunks = split_into_chunks(video_path, video_id, dry_run=not video_exists)
    # indexer luôn write vào ChromaDB + BM25, dù dùng mock data
    indexed = index_video(
        video_path, video_id,
        chunks=[
            {
                "chunk_id": c.chunk_id, "video_id": c.video_id,
                "start_sec": c.start_sec, "end_sec": c.end_sec,
                "keyframe_paths": c.keyframe_paths, "chunk_path": c.chunk_path,
            }
            for c in chunks
        ],
        dry_run=False,
    )
    console.print(f"[bold green]✓ Đã index {len(indexed)} chunks cho video '{video_id}'[/]")


@cli.command()
@click.argument("video_path")
@click.argument("question")
@click.option("--video-id", default=None)
def query(video_path: str, question: str, video_id: str):
    """Trả lời câu hỏi về video với cited timestamps."""
    video_id = video_id or Path(video_path).stem

    from pipeline.indexer import load_index
    from pipeline.qa import answer_question

    try:
        chunks = load_index(video_id)
    except KeyError:
        console.print(f"[red]Chưa index video '{video_id}'. Chạy 'index' trước.[/]")
        sys.exit(1)

    result = answer_question(question, chunks, video_id)

    # Flatten nested list, parse mọi format Seed có thể trả về, dedup, sort
    import re as _re
    def _flat(x):
        return [i for item in x for i in (item if isinstance(item, list) else [item])]
    def _to_floats(v):
        if isinstance(v, (int, float)):
            return [float(v)]
        nums = _re.findall(r"\d+(?:\.\d+)?", str(v))
        return [float(n) for n in nums]
    raw_ts = _flat(result.cited_timestamps)
    clean_ts = sorted(set(n for t in raw_ts for n in _to_floats(t)))
    timestamps_str = ", ".join(f"{t:.0f}s" for t in clean_ts)
    console.print(Panel(
        f"[bold]Câu hỏi:[/] {result.question}\n\n"
        f"[bold green]Trả lời:[/] {result.answer}\n\n"
        f"[bold]Timestamps:[/] {timestamps_str}\n"
        f"[bold]Confidence:[/] {result.confidence:.0%}",
        title="Q&A Result",
    ))


@cli.command()
@click.argument("video_path")
@click.option("--video-id", default=None)
@click.option("--country", default="VN", help="VN hoặc ID")
@click.option("--rules", default="tests/fixtures/compliance_rules.json")
def compliance(video_path: str, video_id: str, country: str, rules: str):
    """Kiểm tra compliance: claims của host vs visual evidence."""
    video_id = video_id or Path(video_path).stem

    from pipeline.indexer import load_index
    from analytics.compliance import run_compliance_check

    try:
        chunks = load_index(video_id)
    except KeyError:
        console.print(f"[red]Chưa index video '{video_id}'. Chạy 'index' trước.[/]")
        sys.exit(1)

    with open(rules, encoding="utf-8") as f:
        ruleset = json.load(f)

    report = run_compliance_check(chunks, ruleset, country=country)
    console.print(
        f"\n[bold]Compliance check hoàn thành:[/] {report.total_violations} violations tìm thấy"
    )


if __name__ == "__main__":
    cli()
