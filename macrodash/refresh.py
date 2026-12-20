"""CLI: fetch FRED data, score, and write site/snapshot.json.

    python -m macrodash.refresh                       # live (FRED_API_KEY optional)
    python -m macrodash.refresh --fixtures tests/fixtures   # offline
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import requests

from . import composite, fred
from .config import load_config
from .indicators import compute_metrics, shift_months
from .scoring import LEVEL_NAMES, is_stale, score_indicator

STATE_LABELS = {"green": "绿灯", "yellow": "黄灯", "red": "红灯"}


def load_previous(source: str | None) -> dict | None:
    if not source:
        return None
    try:
        if source.startswith(("http://", "https://")):
            resp = requests.get(source, timeout=30)
            resp.raise_for_status()
            return resp.json()
        p = Path(source)
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:  # previous snapshot is best-effort
        print(f"warning: could not load previous snapshot ({e}); starting fresh", file=sys.stderr)
    return None


def format_actions(cfg: dict) -> dict:
    params = {**cfg["allocation"], **cfg["composite"]}
    return {
        state: {
            "title": a["title"],
            "summary": a["summary"],
            "items": [item.format(**params) for item in a["items"]],
        }
        for state, a in cfg["actions"].items()
    }


def bands(ind: dict) -> list[dict]:
    if ind.get("kind") == "curve":
        c = ind["curve"]
        return [{"label": "规则", "text":
                 f"绿: >0 且近{c['inversion_lookback_months']}个月无倒挂 · 黄: 倒挂中或倒挂后转正 · "
                 f"红: 倒挂后转正且较{c['steepen_window_months']}个月低点回升 ≥{c['steepen_red_bp']}bp"}]
    out = []
    for r in ind["rules"]:
        unit = r.get("unit", "")
        parts = []
        if r.get("yellow") is not None:
            parts.append(f"黄 {'>' if r.get('yellow_strict') else '≥'}{r['yellow']}{unit}")
        if r.get("red") is not None:
            parts.append(f"红 {'>' if r.get('red_strict') else '≥'}{r['red']}{unit}")
        out.append({"label": r.get("label", r["metric"]), "metric": r["metric"],
                    "unit": unit, "text": " · ".join(parts)})
    return out


def build_snapshot(cfg: dict, series_by_id: dict, errors: dict, today: date,
                   previous: dict | None) -> dict:
    dims = {d["id"]: {"id": d["id"], "name": d["name"], "indicators": []} for d in cfg["dimensions"]}

    for ind_id, ind in cfg["indicators"].items():
        series = series_by_id.get(ind["series"]) or []
        metrics = compute_metrics(series, ind.get("curve"))
        as_of = series[-1][0] if series else None
        stale = is_stale(as_of, today, ind["stale_days"])
        score, reasons = (None, []) if stale else score_indicator(ind, metrics)
        display_metric = ind.get("display_metric", "value")
        dims[ind["dimension"]]["indicators"].append({
            "id": ind_id,
            "name": ind["name"],
            "series": ind["series"],
            "unit": ind.get("unit", ""),
            "value": metrics.get(display_metric),
            "metrics": {k: v for k, v in metrics.items() if not isinstance(v, bool)},
            "flags": {k: v for k, v in metrics.items() if isinstance(v, bool)},
            "score": score,
            "reasons": reasons,
            "as_of": as_of.isoformat() if as_of else None,
            "stale": stale,
            "error": errors.get(ind["series"]),
            "bands": bands(ind),
        })

    dim_scores: dict[str, int | None] = {}
    for d in dims.values():
        scores = [i["score"] for i in d["indicators"] if i["score"] is not None]
        d["score"] = max(scores) if scores else None
        dim_scores[d["id"]] = d["score"]

    raw = composite.raw_state(dim_scores, cfg)
    history = [h for h in (previous or {}).get("history", []) if h["date"] != today.isoformat()]
    state = composite.apply_hysteresis(raw, history, cfg)
    entry = {"date": today.isoformat(), "raw_state": raw, "state": state,
             "credit": dim_scores.get("credit")}
    history = composite.update_history(history, entry, cfg)

    flagged = sorted((d for d in dims.values() if d["score"]), key=lambda d: -d["score"])
    reason = " · ".join(f"{d['name']}{LEVEL_NAMES[d['score']]}" for d in flagged) or "各维度均处常态"
    if state != raw:
        reason += f"（原始判定为{STATE_LABELS[raw]}，降级待确认）"

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "as_of": today.isoformat(),
        "state": state,
        "raw_state": raw,
        "reason": reason,
        "missing_dimensions": [d["name"] for d in dims.values() if d["score"] is None],
        "dimensions": list(dims.values()),
        "reentry": composite.reentry_progress(history, today, cfg),
        "allocation": cfg["allocation"],
        "actions": format_actions(cfg),
        "history": history,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--out", default="site/snapshot.json")
    ap.add_argument("--prev", help="previous snapshot path or URL (default: --out if it exists)")
    ap.add_argument("--fixtures", help="read series from this directory instead of FRED")
    ap.add_argument("--today", help="override today's date (YYYY-MM-DD)")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    cfg = load_config(args.config)
    series_ids = sorted({i["series"] for i in cfg["indicators"].values()})
    series_by_id: dict = {}
    errors: dict = {}
    api_key = os.environ.get("FRED_API_KEY") or None
    if not api_key and not args.fixtures:
        print("warning: FRED_API_KEY not set; trying public CSV endpoint (may be blocked)", file=sys.stderr)

    if args.today:
        today = date.fromisoformat(args.today)
    else:
        today = datetime.now(timezone.utc).date()
    start = shift_months(today, -12 * cfg["fred"]["history_years"])

    for sid in series_ids:
        try:
            if args.fixtures:
                series_by_id[sid] = fred.load_fixture(args.fixtures, sid)
            else:
                series_by_id[sid] = fred.fetch(sid, start, api_key)
            print(f"{sid}: {len(series_by_id[sid])} obs, last {series_by_id[sid][-1][0] if series_by_id[sid] else '-'}")
        except Exception as e:
            errors[sid] = str(e)
            print(f"{sid}: FAILED {e}", file=sys.stderr)

    if args.fixtures and not args.today:
        today = max((s[-1][0] for s in series_by_id.values() if s), default=today)

    previous = load_previous(args.prev or args.out)
    snap = build_snapshot(cfg, series_by_id, errors, today, previous)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"state={snap['state']} raw={snap['raw_state']} reason={snap['reason']} -> {out}")
    return 1 if len(errors) == len(series_ids) else 0


if __name__ == "__main__":
    sys.exit(main())
