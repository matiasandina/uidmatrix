from __future__ import annotations

from typing import Literal

Precision = Literal["second", "minute", "hour", "day"]


def every(n: int, precision: Precision) -> str:
    if n < 1:
        raise ValueError("n must be >= 1")
    units = {
        "second": "s",
        "minute": "m",
        "hour": "h",
        "day": "d",
    }
    try:
        return f"{n}{units[precision]}"
    except KeyError as exc:
        msg = f"Unsupported precision: {precision!r}"
        raise ValueError(msg) from exc
