# tests/test_real_api.py
"""
Tests cho real API integration — không cần gọi API thật.
Integration tests (cần ARK_API_KEY) được đánh dấu @pytest.mark.integration.
"""
import pytest


def test_parse_api_response_valid_json():
    """Parse JSON hợp lệ phải trả về dict với đầy đủ defaults."""
    from pipeline.indexer import _parse_api_response
    raw = '{"transcript": "xin chào", "energy_level": 8, "language": "vi"}'
    result = _parse_api_response(raw)
    assert result["transcript"] == "xin chào"
    assert result["energy_level"] == 8
    assert result["products"] == []
    assert result["host_claims"] == []


def test_parse_api_response_markdown_fence():
    """JSON bọc trong markdown fence phải được strip và parse đúng."""
    from pipeline.indexer import _parse_api_response
    raw = '```json\n{"transcript": "hello", "language": "vi"}\n```'
    result = _parse_api_response(raw)
    assert result["transcript"] == "hello"
    assert result["language"] == "vi"


def test_parse_api_response_json_buried_in_text():
    """JSON nằm trong đoạn text dài phải được tìm và parse."""
    from pipeline.indexer import _parse_api_response
    raw = 'Đây là kết quả phân tích:\n{"transcript": "xin chào", "energy_level": 6}\nHết.'
    result = _parse_api_response(raw)
    assert result["transcript"] == "xin chào"


def test_parse_api_response_invalid_returns_defaults():
    """Response hoàn toàn không phải JSON → trả về defaults, không raise."""
    from pipeline.indexer import _parse_api_response
    result = _parse_api_response("Tôi không hiểu câu hỏi này.")
    assert result["transcript"] == ""
    assert result["energy_level"] == 5
    assert result["products"] == []
    assert result["emotion"] == "calm"


def test_empty_seed_output_has_all_required_fields():
    """_empty_seed_output phải có đủ 11 trường bắt buộc."""
    from pipeline.indexer import _empty_seed_output
    out = _empty_seed_output()
    required_fields = [
        "transcript", "transcript_en", "language", "scene_description",
        "products", "on_screen_text", "audio_events", "energy_level",
        "emotion", "host_claims", "compliance_flags",
    ]
    for field in required_fields:
        assert field in out, f"Thiếu field: {field}"


def test_call_seed_api_raises_on_missing_file():
    """_call_seed_api phải raise FileNotFoundError ngay nếu file không tồn tại."""
    from pipeline.indexer import _call_seed_api
    with pytest.raises(FileNotFoundError, match="Chunk video không tồn tại"):
        _call_seed_api("/nonexistent/path/chunk_0000.mp4")
