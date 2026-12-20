"""FRED data access.

With an API key the official JSON API is used (recommended). Without one, the
public fredgraph.csv download is tried as a best-effort fallback; it is
sometimes blocked (HTTP 403) for non-browser clients. Both return [(date, float), ...] ascending,
with missing values (".") dropped.
"""
from __future__ import annotations

import csv
import io
import json
import time
from datetime import date
from pathlib import Path

import requests

API_URL = "https://api.stlouisfed.org/fred/series/observations"
CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"

Series = list[tuple[date, float]]


def _clean(rows) -> Series:
    out: Series = []
    for d, v in rows:
        v = (v or "").strip()
        if v in ("", "."):
            continue
        out.append((date.fromisoformat(d), float(v)))
    out.sort(key=lambda x: x[0])
    return out


def _get(url: str, params: dict, retries: int = 3) -> requests.Response:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, timeout=30,
                                headers={"User-Agent": "macrodash/0.1"})
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:  # noqa: PERF203
            last = e
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status is not None and 400 <= status < 500 and status != 429:
                break  # client errors (bad key, blocked, unknown series) won't fix themselves
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"FRED request failed: {last}")


def fetch(series_id: str, start: date, api_key: str | None = None) -> Series:
    if api_key:
        resp = _get(API_URL, {"series_id": series_id, "api_key": api_key,
                              "file_type": "json", "observation_start": start.isoformat()})
        obs = resp.json()["observations"]
        return _clean((o["date"], o["value"]) for o in obs)
    resp = _get(CSV_URL, {"id": series_id, "cosd": start.isoformat()})
    reader = csv.reader(io.StringIO(resp.text))
    next(reader, None)  # header
    return _clean((row[0], row[1]) for row in reader if len(row) >= 2)


def load_fixture(fixtures_dir: str | Path, series_id: str) -> Series:
    """Fixture files use FRED's JSON API shape: {"observations": [{"date","value"}]}."""
    path = Path(fixtures_dir) / f"{series_id}.json"
    with open(path, encoding="utf-8") as f:
        obs = json.load(f)["observations"]
    return _clean((o["date"], o["value"]) for o in obs)
