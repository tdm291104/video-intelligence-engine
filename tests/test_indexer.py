import pytest
from pipeline.indexer import index_video, load_index


def test_mock_backend_loads_fixtures():
    """Mock backend must load exactly 10 chunks from fixtures."""
    index = index_video("sample_video.mp4", "vid001", dry_run=True)
    assert len(index) == 10
    assert index[0]["chunk_id"] == "vid001_chunk_0000"


def test_index_has_seed_output():
    """Each indexed chunk must have seed_output with transcript."""
    index = index_video("sample_video.mp4", "vid001", dry_run=True)
    for chunk in index:
        assert "seed_output" in chunk
        assert "transcript" in chunk["seed_output"]


def test_load_index_returns_same_data():
    """load_index must return previously indexed data."""
    index_video("sample_video.mp4", "vid001", dry_run=True)
    loaded = load_index("vid001")
    assert len(loaded) == 10


def test_index_has_required_chunk_fields():
    """Each chunk must have chunk_id, video_id, start_sec, end_sec."""
    index = index_video("sample_video.mp4", "vid001", dry_run=True)
    for chunk in index:
        assert "chunk_id" in chunk
        assert "video_id" in chunk
        assert "start_sec" in chunk
        assert "end_sec" in chunk
