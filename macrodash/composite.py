"""Pure functions: dimension scores + history -> composite state."""
from __future__ import annotations

from datetime import date

from .scoring import RED, YELLOW

STATE_NAMES = ("green", "yellow", "red")
LEVEL = {s: i for i, s in enumerate(STATE_NAMES)}


def raw_state(dim_scores: dict[str, int | None], cfg: dict) -> str:
    c = cfg["composite"]
    scores = [s for s in dim_scores.values() if s is not None]
    reds = sum(1 for s in scores if s >= RED)
    warns = sum(1 for s in scores if s >= YELLOW)
    key_red = any(dim_scores.get(k) == RED for k in c["red_key_dims"])
    if reds >= c["red_min_red_dims"] or (warns >= c["red_min_warn_dims"] and key_red):
        return "red"
    if warns >= c["yellow_min_warn_dims"] or reds >= c["yellow_min_red_dims"]:
        return "yellow"
    return "green"


def apply_hysteresis(raw: str, history: list[dict], cfg: dict) -> str:
    """Upgrades apply immediately; downgrades need N consecutive lower raw states.

    `history` holds earlier refreshes (oldest first), each {date, raw_state, state, ...}.
    """
    if not history:
        return raw
    prev = history[-1]["state"]
    if LEVEL[raw] >= LEVEL[prev]:
        return raw
    n = cfg["composite"]["downgrade_confirmations"]
    recent = [raw] + [h["raw_state"] for h in reversed(history[-(n - 1):])] if n > 1 else [raw]
    if len(recent) < n or any(LEVEL[r] >= LEVEL[prev] for r in recent):
        return prev
    return STATE_NAMES[max(LEVEL[r] for r in recent)]


def reentry_progress(history: list[dict], today: date, cfg: dict) -> dict | None:
    """Weeks Credit <= Yellow and composite <= Yellow, counted since the last Red.

    `history` already includes today's entry. None if Red never appeared.
    """
    if not any(h["state"] == "red" for h in history):
        return None
    need = cfg["composite"]["reentry_weeks"]
    start: date | None = None
    for h in reversed(history):
        credit = h.get("credit")
        if h["state"] == "red" or credit is None or credit >= RED:
            break
        start = date.fromisoformat(h["date"])
    weeks = 0.0 if start is None else (today - start).days / 7
    return {"weeks": round(weeks, 1), "required": need, "met": weeks >= need}


def update_history(history: list[dict], entry: dict, cfg: dict) -> list[dict]:
    """Drop any same-day entry (manual re-runs), append, and cap the length."""
    out = [h for h in history if h["date"] != entry["date"]] + [entry]
    return out[-cfg["composite"]["history_max"]:]
