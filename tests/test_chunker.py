import pytest
from pipeline.chunker import (
    ChunkMetadata,
    _fixed_chunks,
    extract_keyframes,
)


def test_chunk_metadata_shape():
    chunk = ChunkMetadata(
        chunk_id="vid001_chunk_0000",
        video_id="vid001",
        start_sec=0.0,
        end_sec=30.0,
        keyframe_paths=["a.jpg", "b.jpg", "c.jpg"],
        chunk_path="storage/chunks/vid001_chunk_0000.mp4",
    )
    assert chunk.chunk_id == "vid001_chunk_0000"
    assert chunk.duration_sec == 30.0


def test_fixed_chunks_with_overlap():
    """_fixed_chunks must create chunks with step = 30-5 = 25s."""
    chunks = _fixed_chunks(duration=95.0, video_id="vid001")
    # step=25: starts at 0, 25, 50, 75
    assert chunks[0].start_sec == 0.0
    assert chunks[1].start_sec == 25.0
    assert chunks[2].start_sec == 50.0
    assert chunks[3].start_sec == 75.0
    assert len(chunks) == 4


def test_chunk_ids_unique():
    chunks = _fixed_chunks(duration=120.0, video_id="vid001")
    ids = [c.chunk_id for c in chunks]
    assert len(ids) == len(set(ids))


def test_keyframe_paths_naming():
    """Each chunk must have 3 keyframes: start, mid, end."""
    paths = extract_keyframes(
        "vid001", "vid001_chunk_0000", 0.0, 30.0, dry_run=True
    )
    assert len(paths) == 3
    assert paths[0].endswith("_start.jpg")
    assert paths[1].endswith("_mid.jpg")
    assert paths[2].endswith("_end.jpg")


def test_chunk_duration_property():
    chunk = ChunkMetadata(
        chunk_id="test_chunk",
        video_id="vid001",
        start_sec=10.0,
        end_sec=40.0,
    )
    assert chunk.duration_sec == 30.0
