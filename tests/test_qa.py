import pytest
from pipeline.qa import answer_question, parse_seed_response, QAResult


def test_parse_valid_json():
    """Parse normal JSON response."""
    raw = '{"answer": "Áo thun trắng", "cited_timestamps": [30.0], "confidence": 0.9}'
    result = parse_seed_response(raw)
    assert result["answer"] == "Áo thun trắng"
    assert result["cited_timestamps"] == [30.0]


def test_parse_json_with_markdown_fence():
    """Parse JSON wrapped in markdown code fence."""
    raw = '```json\n{"answer": "Quần jean", "cited_timestamps": [150.0], "confidence": 0.8}\n```'
    result = parse_seed_response(raw)
    assert result["answer"] == "Quần jean"


def test_parse_missing_field_returns_default():
    """JSON missing optional fields → return defaults, don't crash."""
    raw = '{"answer": "Test"}'
    result = parse_seed_response(raw)
    assert result["cited_timestamps"] == []
    assert result["confidence"] == 0.5


def test_parse_completely_invalid_json():
    """Completely invalid JSON → return error response, don't raise."""
    raw = "Xin lỗi tôi không hiểu câu hỏi."
    result = parse_seed_response(raw)
    assert isinstance(result, dict)
    assert "answer" in result


def test_answer_question_mock_mode():
    """Mock mode: returns answer from mock data without API call."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    result = answer_question(
        question="Sản phẩm nào được demo đầu tiên?",
        chunks=chunks,
        video_id="vid001",
    )
    assert isinstance(result, QAResult)
    assert len(result.answer) > 0
    assert isinstance(result.cited_timestamps, list)
    assert isinstance(result.confidence, float)
