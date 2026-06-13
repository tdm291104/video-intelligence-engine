"""Energy curve aggregation — detect peaks and drops in livestream energy."""
from dataclasses import dataclass, field
from typing import List, Dict, Any

from rich.console import Console

console = Console()


@dataclass
class EnergyPoint:
    """Một điểm dữ liệu trên đường cong năng lượng."""
    chunk_id: str
    timestamp_sec: float
    energy_level: int
    emotion: str
    audio_events: List[str] = field(default_factory=list)


@dataclass
class EnergyCurve:
    """Đường cong năng lượng của một video."""
    video_id: str
    data_points: List[EnergyPoint] = field(default_factory=list)

    @property
    def average_energy(self) -> float:
        """Tính trung bình năng lượng của tất cả các điểm."""
        if not self.data_points:
            return 0.0
        return sum(p.energy_level for p in self.data_points) / len(self.data_points)


def build_energy_curve(chunks: List[Dict[str, Any]]) -> EnergyCurve:
    """Xây dựng đường cong năng lượng từ các chunk đã được index."""
    sorted_chunks = sorted(chunks, key=lambda c: c["start_sec"])
    video_id = sorted_chunks[0]["video_id"] if sorted_chunks else "unknown"
    curve = EnergyCurve(video_id=video_id)

    for chunk in sorted_chunks:
        so = chunk["seed_output"]
        audio_event_names = [e["event"] for e in so.get("audio_events", [])]
        curve.data_points.append(EnergyPoint(
            chunk_id=chunk["chunk_id"],
            timestamp_sec=float(chunk["start_sec"]),
            energy_level=int(so.get("energy_level", 5)),
            emotion=str(so.get("emotion", "calm")),
            audio_events=audio_event_names,
        ))

    console.print(
        f"[cyan]Energy curve:[/] {len(curve.data_points)} điểm | "
        f"avg={curve.average_energy:.1f}"
    )
    return curve


def detect_peaks(
    curve: EnergyCurve,
    threshold: int = 8,
    mode: str = "peak",
) -> List[EnergyPoint]:
    """
    Phát hiện các đỉnh (energy >= threshold) hoặc các điểm thấp (energy <= threshold).
    mode: "peak" | "drop"
    """
    if mode == "peak":
        return [p for p in curve.data_points if p.energy_level >= threshold]
    elif mode == "drop":
        return [p for p in curve.data_points if p.energy_level <= threshold]
    return []
