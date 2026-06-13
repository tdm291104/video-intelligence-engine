"""Tests for energy_curve.py — detect peaks and drops in livestream energy."""
import pytest
from analytics.energy_curve import build_energy_curve, EnergyCurve, detect_peaks


def test_energy_curve_has_all_chunks():
    """Verify that all chunks are included in the energy curve."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    curve = build_energy_curve(chunks)
    assert len(curve.data_points) == len(chunks)


def test_detect_peak_at_chunk8():
    """chunk_0008 has energy=10 → must be detected as peak (threshold=8)."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    curve = build_energy_curve(chunks)
    peaks = detect_peaks(curve, threshold=8)
    peak_chunk_ids = [p.chunk_id for p in peaks]
    assert "vid001_chunk_0008" in peak_chunk_ids


def test_detect_drop_at_chunk0():
    """chunk_0000 has energy=4 → must be detected as drop (threshold=4)."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    curve = build_energy_curve(chunks)
    drops = detect_peaks(curve, threshold=4, mode="drop")
    drop_ids = [d.chunk_id for d in drops]
    assert "vid001_chunk_0000" in drop_ids


def test_average_energy():
    """Average energy must be between 1 and 10."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    curve = build_energy_curve(chunks)
    assert 1.0 <= curve.average_energy <= 10.0


def test_audio_events_captured():
    """chunk_0008 audio events (applause, chat_cheer etc.) must be in data_points."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    curve = build_energy_curve(chunks)
    peak_point = next(p for p in curve.data_points if p.chunk_id == "vid001_chunk_0008")
    assert "applause" in peak_point.audio_events
