"""Timing of a narrated track: where each line starts and ends in the merged WAV (ADR 0025).
The times come from the measured clip lengths, never from a text estimate."""

from dataclasses import dataclass


@dataclass(frozen=True)
class LineTime:
    number: int  # 1 is the first line. The same number names the numbered WAV
    text: str
    start_s: float
    end_s: float


def line_times(lines: list[str], durations: list[float], gap_s: float, lead_s: float = 0.0):
    """Lines play in order with `gap_s` of silence between them, after `lead_s` of silence."""
    if len(lines) != len(durations):
        raise ValueError("each line needs one measured length")
    if gap_s < 0 or lead_s < 0 or any(length <= 0 for length in durations):
        raise ValueError("gap, lead and every length must be positive numbers")
    times, at = [], lead_s
    for number, (text, length) in enumerate(zip(lines, durations, strict=True), start=1):
        times.append(LineTime(number, text, round(at, 3), round(at + length, 3)))
        at += length + gap_s
    return times


def timestamps_json(times: list[LineTime], total_s: float) -> dict:
    return {
        "total_s": round(total_s, 3),
        "lines": [
            {
                "number": entry.number,
                "text": entry.text,
                "start_s": entry.start_s,
                "end_s": entry.end_s,
            }
            for entry in times
        ],
    }
