# pipeline/chunker.py
"""
Chunker — splits video into ~30s chunks using PySceneDetect.
Falls back to fixed-duration if scene detection fails.
"""
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from rich.console import Console
from rich.progress import track

import config

console = Console()


@dataclass
class ChunkMetadata:
    chunk_id: str
    video_id: str
    start_sec: float
    end_sec: float
    keyframe_paths: List[str] = field(default_factory=list)
    chunk_path: str = ""

    @property
    def duration_sec(self) -> float:
        return self.end_sec - self.start_sec


def _get_video_duration(video_path: str) -> float:
    """Get video duration in seconds using ffprobe."""
    import json as _json
    result = subprocess.run(
        [
            "ffprobe", "-v", "quiet", "-print_format", "json",
            "-show_entries", "format=duration", video_path,
        ],
        capture_output=True, text=True, check=True,
    )
    data = _json.loads(result.stdout)
    return float(data["format"]["duration"])


def detect_scenes(video_path: str) -> List[float]:
    """
    Use PySceneDetect to find scene boundaries.
    Returns list of timestamps (seconds) where scenes change.
    """
    from scenedetect import detect, ContentDetector
    scene_list = detect(video_path, ContentDetector(threshold=config.SCENE_THRESHOLD))
    boundaries = [0.0]
    for scene in scene_list:
        boundaries.append(scene[1].get_seconds())
    return boundaries


def _boundaries_to_chunks(
    boundaries: List[float],
    duration: float,
    video_id: str,
    target_sec: int = None,
    overlap_sec: int = None,
) -> List[ChunkMetadata]:
    """Convert scene boundaries to chunk metadata with overlap."""
    target_sec = target_sec or config.CHUNK_DURATION_SEC
    overlap_sec = overlap_sec or config.OVERLAP_SEC
    chunks: List[ChunkMetadata] = []
    i = 0
    chunk_idx = 0
    start = 0.0

    while start < duration:
        end = min(duration, start + target_sec)
        chunk_id = f"{video_id}_chunk_{chunk_idx:04d}"
        chunks.append(ChunkMetadata(
            chunk_id=chunk_id, video_id=video_id,
            start_sec=start, end_sec=end,
        ))
        chunk_idx += 1
        if end >= duration:
            break

        # Skip boundaries already covered by this chunk, then anchor the
        # next chunk to the following boundary (with overlap). If no
        # boundary remains ahead, fall back to a fixed step so the whole
        # video keeps getting covered (e.g. when scene detection finds
        # few or no cuts).
        while i < len(boundaries) and boundaries[i] <= end:
            i += 1
        if i < len(boundaries):
            start = boundaries[i] - overlap_sec
        else:
            start = end - overlap_sec

    return chunks


def _fixed_chunks(
    duration: float,
    video_id: str,
    target_sec: int = None,
    overlap_sec: int = None,
) -> List[ChunkMetadata]:
    """Fallback: fixed-duration chunks with overlap."""
    target_sec = target_sec or config.CHUNK_DURATION_SEC
    overlap_sec = overlap_sec or config.OVERLAP_SEC
    chunks: List[ChunkMetadata] = []
    step = target_sec - overlap_sec
    start = 0.0
    idx = 0
    while start < duration:
        end = min(start + target_sec, duration)
        chunk_id = f"{video_id}_chunk_{idx:04d}"
        chunks.append(ChunkMetadata(
            chunk_id=chunk_id, video_id=video_id,
            start_sec=start, end_sec=end,
        ))
        idx += 1
        start += step
    return chunks


def extract_keyframes(
    video_id: str,
    chunk_id: str,
    start_sec: float,
    end_sec: float,
    video_path: str = "",
    dry_run: bool = False,
) -> List[str]:
    """Extract 3 keyframes (start, mid, end) from a chunk."""
    out_dir = Path(config.KEYFRAMES_PATH) / video_id
    out_dir.mkdir(parents=True, exist_ok=True)

    timestamps = {
        "start": start_sec + 0.5,
        "mid": (start_sec + end_sec) / 2,
        "end": max(start_sec + 0.5, end_sec - 0.5),
    }
    paths = []
    for label, ts in timestamps.items():
        out_path = str(out_dir / f"{chunk_id}_{label}.jpg")
        paths.append(out_path)
        if not dry_run and video_path:
            subprocess.run(
                ["ffmpeg", "-ss", str(ts), "-i", video_path,
                 "-vframes", "1", "-q:v", "2", out_path, "-y"],
                capture_output=True, check=True,
            )
    return paths


def _extract_chunk_video(
    video_path: str, chunk: ChunkMetadata, dry_run: bool = False
) -> str:
    """Extract video segment for a chunk using ffmpeg."""
    out_dir = Path(config.CHUNKS_PATH) / chunk.video_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = str(out_dir / f"{chunk.chunk_id}.mp4")
    chunk.chunk_path = out_path
    if not dry_run:
        subprocess.run(
            [
                "ffmpeg", "-ss", str(chunk.start_sec),
                "-i", video_path,
                "-t", str(chunk.duration_sec),
                "-c", "copy", out_path, "-y",
            ],
            capture_output=True, check=True,
        )
    return out_path


def split_into_chunks(
    video_path: str,
    video_id: str,
    dry_run: bool = False,
) -> List[ChunkMetadata]:
    """
    Main pipeline: detect scenes → create chunks → extract keyframes + video segments.
    Falls back to fixed 30s chunks if PySceneDetect fails.
    """
    console.print(f"[bold cyan]Bắt đầu phân tích video:[/] {video_path}")

    duration = None
    chunks = None

    if not dry_run:
        try:
            duration = _get_video_duration(video_path)
            boundaries = detect_scenes(video_path)
            console.print(f"[green]Phát hiện {len(boundaries)} scene boundaries[/]")
            chunks = _boundaries_to_chunks(boundaries, duration, video_id)
        except Exception as e:
            console.print(f"[yellow]Scene detection thất bại ({e}), dùng fixed 30s fallback[/]")
            if duration is None:
                try:
                    duration = _get_video_duration(video_path)
                except Exception:
                    duration = 90.0
            chunks = _fixed_chunks(duration, video_id)
    else:
        console.print(f"[yellow]Dry run mode — dùng fixed 30s fallback[/]")
        chunks = _fixed_chunks(90.0, video_id)

    console.print(f"[green]Tổng số chunks: {len(chunks)}[/]")

    for chunk in track(chunks, description="Extracting keyframes..."):
        chunk.keyframe_paths = extract_keyframes(
            chunk.video_id, chunk.chunk_id,
            chunk.start_sec, chunk.end_sec,
            video_path=video_path, dry_run=dry_run,
        )
        if not dry_run:
            _extract_chunk_video(video_path, chunk, dry_run=dry_run)

    return chunks


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        result = split_into_chunks(sys.argv[1], Path(sys.argv[1]).stem, dry_run=False)
        console.print(f"[bold green]Hoàn thành! {len(result)} chunks[/]")
    else:
        console.print("[yellow]Usage: python -m pipeline.chunker <video_path>[/]")
