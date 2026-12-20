"""Generate synthetic FRED-shaped fixtures for offline runs (a 'Yellow' scenario).

    python scripts/make_fixtures.py tests/fixtures
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

END = date(2026, 12, 18)
START = date(2023, 12, 1)


def daily(fn):
    d, out = START, []
    while d <= END:
        if d.weekday() < 5:
            out.append((d, fn((d - START).days)))
        d += timedelta(days=1)
    return out


def weekly(fn, weekday):
    d = START + timedelta(days=(weekday - START.weekday()) % 7)
    out = []
    while d <= END:
        out.append((d, fn((d - START).days)))
        d += timedelta(weeks=1)
    return out


def monthly(fn, last=date(2026, 11, 1)):
    out, y, m = [], START.year, START.month
    while date(y, m, 1) <= last:
        out.append((date(y, m, 1), fn((y - START.year) * 12 + m - START.month)))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


SERIES = {
    # Credit calm: ~3.1%, small wiggle.
    "BAMLH0A0HYM2": daily(lambda t: 3.1 + 0.2 * math.sin(t / 60)),
    # Curve inverted until late 2024, positive since -> Yellow (post-inversion window).
    "T10Y3M": daily(lambda t: -1.2 + t * 0.0025 if t < 700 else 0.55 + 0.05 * math.sin(t / 30)),
    # Sahm rule drifting up to ~0.37 -> Yellow.
    "SAHMREALTIME": monthly(lambda i: 0.10 + i * 0.0075),
    # Claims stable ~225k.
    "ICSA": weekly(lambda t: 225000 + 8000 * math.sin(t / 45), weekday=5),
    # Real yield flat ~1.9%.
    "DFII10": daily(lambda t: 1.9 + 0.1 * math.sin(t / 90)),
    # Core PCE index growing ~2.9%/yr -> Yellow.
    "PCEPILFE": monthly(lambda i: 120.0 * (1.029 ** (i / 12))),
    # Financial conditions loose.
    "NFCI": weekly(lambda t: -0.50 + 0.03 * math.sin(t / 50), weekday=4),
}


def main(out_dir: str) -> None:
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    for sid, obs in SERIES.items():
        data = {"observations": [{"date": d.isoformat(), "value": f"{v:.4f}"} for d, v in obs]}
        (p / f"{sid}.json").write_text(json.dumps(data), encoding="utf-8")
        print(sid, len(obs))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures")
