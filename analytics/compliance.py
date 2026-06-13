# analytics/compliance.py
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from rich.console import Console
from rich.table import Table

console = Console()


@dataclass
class TemporalViolation:
    chunk_id: str
    video_id: str
    timestamp_sec: float
    condition_a: str
    condition_b: str
    mode: str
    matched_claim: str = ""
    rule_id: str = ""
    severity: str = "medium"


@dataclass
class ComplianceReport:
    video_id: str
    violations: List[TemporalViolation] = field(default_factory=list)

    @property
    def total_violations(self) -> int:
        return len(self.violations)

    @property
    def by_severity(self) -> Dict[str, int]:
        result: Dict[str, int] = {"high": 0, "medium": 0, "low": 0}
        for v in self.violations:
            result[v.severity] = result.get(v.severity, 0) + 1
        return result


def _chunk_has_claim(chunk: Dict[str, Any], claim_pattern: str) -> Optional[str]:
    """Kiểm tra chunk có chứa claim khớp với pattern không."""
    so = chunk.get("seed_output", {})
    pattern_lower = claim_pattern.lower()
    for claim in so.get("host_claims", []):
        if re.search(pattern_lower, claim.lower()):
            return claim
    return None


def _chunk_has_evidence(chunk: Dict[str, Any], evidence_type: str) -> bool:
    """Kiểm tra chunk có bằng chứng theo loại được chỉ định."""
    so = chunk.get("seed_output", {})
    if evidence_type == "certificate_shown":
        # Kiểm tra sản phẩm có action certificate_shown
        return any(p.get("action") == "certificate_shown" for p in so.get("products", []))
    if evidence_type == "citation_shown":
        # Kiểm tra on_screen_text có category certificate
        return any(t.get("category") == "certificate" for t in so.get("on_screen_text", []))
    if evidence_type in ("disclaimer_text", "disclaimer"):
        # Kiểm tra on_screen_text có category disclaimer
        return any(t.get("category") == "disclaimer" for t in so.get("on_screen_text", []))
    if evidence_type == "price":
        # Kiểm tra on_screen_text có category price HOẶC sản phẩm có action price_shown
        return (
            any(t.get("category") == "price" for t in so.get("on_screen_text", []))
            or any(p.get("action") == "price_shown" for p in so.get("products", []))
        )
    if evidence_type == "promotion":
        # Kiểm tra on_screen_text có category promotion
        return any(t.get("category") == "promotion" for t in so.get("on_screen_text", []))
    return False


def _get_chunks_in_window(
    all_chunks: List[Dict[str, Any]],
    center_start: float,
    center_end: float,
    window_sec: float,
) -> List[Dict[str, Any]]:
    """Lấy tất cả chunks nằm trong cửa sổ thời gian ±window_sec quanh chunk trung tâm."""
    window_start = center_start - window_sec
    window_end = center_end + window_sec
    return [
        c for c in all_chunks
        if c["end_sec"] > window_start and c["start_sec"] < window_end
    ]


def temporal_query(
    chunks: List[Dict[str, Any]],
    condition_a: str,
    condition_b: str,
    window_sec: float = 5.0,
    mode: str = "absent",
) -> List[TemporalViolation]:
    """
    Tìm vi phạm dựa trên điều kiện thời gian.

    condition_a: điều kiện kích hoạt ("claim:<pattern>" hoặc "evidence:<type>")
    condition_b: điều kiện cần kiểm tra ("claim:<pattern>" hoặc "evidence:<type>")
    window_sec: cửa sổ thời gian (giây) để tìm condition_b
    mode: "absent" = vi phạm khi không có condition_b, "present" = vi phạm khi có condition_b
    """
    violations: List[TemporalViolation] = []

    for chunk in chunks:
        matched_claim = None

        # Kiểm tra condition_a có khớp với chunk này không
        if condition_a.startswith("claim:"):
            pattern = condition_a[len("claim:"):]
            matched_claim = _chunk_has_claim(chunk, pattern)
            if matched_claim is None:
                continue
        elif condition_a.startswith("evidence:"):
            ev_type = condition_a[len("evidence:"):]
            if not _chunk_has_evidence(chunk, ev_type):
                continue
            matched_claim = ev_type

        # Lấy tất cả chunks trong cửa sổ thời gian
        window_chunks = _get_chunks_in_window(
            chunks, chunk["start_sec"], chunk["end_sec"], window_sec
        )

        # Kiểm tra condition_b trong cửa sổ
        b_found = False
        if condition_b.startswith("evidence:"):
            ev_type = condition_b[len("evidence:"):]
            b_found = any(_chunk_has_evidence(wc, ev_type) for wc in window_chunks)
        elif condition_b.startswith("claim:"):
            pattern = condition_b[len("claim:"):]
            b_found = any(_chunk_has_claim(wc, pattern) is not None for wc in window_chunks)

        # Xác định vi phạm
        is_violation = (mode == "absent" and not b_found) or (mode == "present" and b_found)
        if is_violation:
            violations.append(TemporalViolation(
                chunk_id=chunk["chunk_id"],
                video_id=chunk["video_id"],
                timestamp_sec=float(chunk["start_sec"]),
                condition_a=condition_a,
                condition_b=condition_b,
                mode=mode,
                matched_claim=matched_claim or "",
            ))

    return violations


def run_compliance_check(
    chunks: List[Dict[str, Any]],
    rules: List[Dict[str, Any]],
    country: str = "VN",
) -> ComplianceReport:
    """
    Chạy kiểm tra compliance đầy đủ cho một danh sách chunks.

    Trả về ComplianceReport với tất cả vi phạm được phát hiện.
    """
    video_id = chunks[0]["video_id"] if chunks else "unknown"
    report = ComplianceReport(video_id=video_id)

    # Lọc rules theo quốc gia
    country_rules = [r for r in rules if r.get("country", "VN") == country]
    console.print(f"[cyan]Kiểm tra compliance:[/] {len(country_rules)} rules ({country})")

    for rule in country_rules:
        rule_id = rule["rule_id"]
        severity = rule.get("severity", "medium")
        window = float(rule.get("required_within_sec", 5))

        # Xử lý trigger_claim_patterns: claim phải có bằng chứng đi kèm
        if "trigger_claim_patterns" in rule:
            for pattern in rule["trigger_claim_patterns"]:
                for evidence_type in rule.get("required_evidence_types", []):
                    violations = temporal_query(
                        chunks=chunks,
                        condition_a=f"claim:{pattern}",
                        condition_b=f"evidence:{evidence_type}",
                        window_sec=window,
                        mode="absent",
                    )
                    for v in violations:
                        v.rule_id = rule_id
                        v.severity = severity
                    report.violations.extend(violations)

        # Xử lý forbidden_claim_patterns: claim bị cấm trừ khi có exception
        if "forbidden_claim_patterns" in rule:
            for pattern in rule["forbidden_claim_patterns"]:
                for exception_type in rule.get("exception_evidence_types", []):
                    violations = temporal_query(
                        chunks=chunks,
                        condition_a=f"claim:{pattern}",
                        condition_b=f"evidence:{exception_type}",
                        window_sec=window,
                        mode="absent",
                    )
                    for v in violations:
                        v.rule_id = rule_id
                        v.severity = severity
                    report.violations.extend(violations)

    # Loại bỏ vi phạm trùng lặp theo (chunk_id, rule_id)
    seen = set()
    deduped = []
    for v in report.violations:
        key = (v.chunk_id, v.rule_id)
        if key not in seen:
            seen.add(key)
            deduped.append(v)
    report.violations = deduped

    _print_compliance_report(report)
    return report


def _print_compliance_report(report: ComplianceReport) -> None:
    """In báo cáo compliance ra terminal theo dạng bảng."""
    table = Table(title=f"Compliance Report: {report.video_id}")
    table.add_column("Rule ID", style="bold")
    table.add_column("Chunk", style="cyan")
    table.add_column("Timestamp", style="green")
    table.add_column("Severity", style="red")
    table.add_column("Claim phát hiện")

    for v in report.violations:
        severity_color = {"high": "red", "medium": "yellow", "low": "blue"}.get(v.severity, "white")
        table.add_row(
            v.rule_id,
            v.chunk_id,
            f"{v.timestamp_sec:.1f}s",
            f"[{severity_color}]{v.severity}[/]",
            v.matched_claim[:60],
        )

    console.print(table)
    by_sev = report.by_severity
    console.print(
        f"[bold]Tổng: {report.total_violations} violations[/] | "
        f"[red]High: {by_sev['high']}[/] | "
        f"[yellow]Medium: {by_sev['medium']}[/] | "
        f"[blue]Low: {by_sev['low']}[/]"
    )
