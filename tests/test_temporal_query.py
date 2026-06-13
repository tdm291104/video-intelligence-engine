# tests/test_temporal_query.py
import pytest
from analytics.compliance import temporal_query, TemporalViolation


def test_detect_chinhang_without_certificate():
    """
    Host says 'cam kết chính hãng' (chunk_0003, 75-105s)
    but no certificate shown within ±5s → must detect violation.
    """
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    violations = temporal_query(
        chunks=chunks,
        condition_a="claim:chính hãng",
        condition_b="evidence:certificate_shown",
        window_sec=5,
        mode="absent",
    )
    assert len(violations) >= 1
    flagged_ids = [v.chunk_id for v in violations]
    assert "vid001_chunk_0003" in flagged_ids


def test_price_shown_cooccurs_with_claim():
    """
    Chunk_0002 has '299.000đ' price text AND 'FREE SHIP' promotion text.
    VN-003 trigger 'free ship toàn quốc' has evidence (price/promotion) → NOT a violation.
    """
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    violations = temporal_query(
        chunks=chunks,
        condition_a="claim:free ship",
        condition_b="evidence:promotion",
        window_sec=10,
        mode="absent",
    )
    flagged_ids = [v.chunk_id for v in violations]
    assert "vid001_chunk_0002" not in flagged_ids


def test_so_mot_without_citation():
    """
    Host says 'số 1 thị trường' (chunk_0007, 175-205s) with no citation → must flag.
    """
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    violations = temporal_query(
        chunks=chunks,
        condition_a="claim:số 1",
        condition_b="evidence:citation_shown",
        window_sec=5,
        mode="absent",
    )
    flagged_ids = [v.chunk_id for v in violations]
    assert "vid001_chunk_0007" in flagged_ids
