# tests/test_compliance.py
import json
import pytest
from analytics.compliance import run_compliance_check, ComplianceReport


def test_compliance_detects_vn001_violation():
    """VN-001: 'cam kết chính hãng' without certificate → high severity."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    with open("tests/fixtures/compliance_rules.json") as f:
        rules = json.load(f)
    report = run_compliance_check(chunks, rules, country="VN")
    vn001_violations = [v for v in report.violations if v.rule_id == "VN-001"]
    assert len(vn001_violations) >= 1
    assert vn001_violations[0].severity == "high"


def test_compliance_detects_vn002_violation():
    """VN-002: 'số 1 thị trường' without citation → medium severity."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    with open("tests/fixtures/compliance_rules.json") as f:
        rules = json.load(f)
    report = run_compliance_check(chunks, rules, country="VN")
    vn002_violations = [v for v in report.violations if v.rule_id == "VN-002"]
    assert len(vn002_violations) >= 1


def test_compliance_report_has_summary():
    """Report must have total_violations and by_severity."""
    from tests.fixtures.mock_responses import get_mock_chunks_for_video
    chunks = get_mock_chunks_for_video("vid001")
    with open("tests/fixtures/compliance_rules.json") as f:
        rules = json.load(f)
    report = run_compliance_check(chunks, rules, country="VN")
    assert hasattr(report, "total_violations")
    assert hasattr(report, "by_severity")
    assert report.total_violations >= 2


def test_no_false_positive_on_clean_chunks():
    """Chunks with no host_claims must not be flagged for VN-001/VN-002."""
    from tests.fixtures.mock_responses import MOCK_CHUNKS
    clean_chunks = [MOCK_CHUNKS[0], MOCK_CHUNKS[8], MOCK_CHUNKS[9]]
    with open("tests/fixtures/compliance_rules.json") as f:
        rules = json.load(f)
    report = run_compliance_check(clean_chunks, rules, country="VN")
    vn001 = [v for v in report.violations if v.rule_id == "VN-001"]
    assert all(v.chunk_id not in ["vid001_chunk_0000", "vid001_chunk_0009"] for v in vn001)
