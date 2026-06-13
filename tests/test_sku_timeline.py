import pytest
from analytics.sku_timeline import build_sku_timeline, SKUAppearance


def test_dedup_continuous_sku():
    """
    Áo thun trắng xuất hiện ở chunks 0001-0004 liên tiếp → phải là 1 run (không phải 4).
    """
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    timeline = build_sku_timeline(chunks)
    ao_thun = [t for t in timeline if "thun" in t.sku_name.lower() or "áo" in t.sku_name.lower()]
    assert len(ao_thun) == 1, f"Expected 1 run for áo thun, got {len(ao_thun)}"
    assert ao_thun[0].occurrence_count == 1


def test_two_distinct_skus():
    """Phải có đúng 2 SKU: áo thun và quần jean."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    timeline = build_sku_timeline(chunks)
    assert len(timeline) == 2


def test_screen_time_calculation():
    """Áo thun covers chunks 0001-0004 (25s to 130s) = 4×30s = 120s tổng thời gian."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    timeline = build_sku_timeline(chunks)
    ao_thun = next(t for t in timeline if "thun" in t.sku_name.lower())
    # chunks 0001(25-55), 0002(50-80), 0003(75-105), 0004(100-130) = 4×30s = 120s
    assert ao_thun.total_screen_time_sec == pytest.approx(120.0, abs=5.0)


def test_visible_vs_mention_distinction():
    """Quần jean chunk_0007 có visible_in_frame=False → phải tính là mention."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    timeline = build_sku_timeline(chunks)
    jean = next(t for t in timeline if "jean" in t.sku_name.lower())
    assert jean.mention_only_count >= 1


def test_first_seen_ordering():
    """Áo thun xuất hiện trước quần jean."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    timeline = build_sku_timeline(chunks)
    assert timeline[0].first_seen_sec < timeline[1].first_seen_sec
