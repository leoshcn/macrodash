"""Pure functions: metrics + config -> score (0 green, 1 yellow, 2 red)."""
from __future__ import annotations

from datetime import date

GREEN, YELLOW, RED = 0, 1, 2
LEVEL_NAMES = {GREEN: "绿", YELLOW: "黄", RED: "红"}


def _hit(x: float, threshold, strict: bool) -> bool:
    if threshold is None:
        return False
    return x > threshold if strict else x >= threshold


def rule_level(x: float, rule: dict) -> int:
    if _hit(x, rule.get("red"), rule.get("red_strict", False)):
        return RED
    if _hit(x, rule.get("yellow"), rule.get("yellow_strict", False)):
        return YELLOW
    return GREEN


def rules_score(metrics: dict, rules: list[dict]) -> tuple[int | None, list[str]]:
    """Max level over rules. Returns (None, ...) if no rule metric is available."""
    score: int | None = None
    reasons: list[str] = []
    for r in rules:
        x = metrics.get(r["metric"])
        if x is None:
            continue
        lvl = rule_level(x, r)
        score = lvl if score is None else max(score, lvl)
        if lvl > GREEN:
            reasons.append(f"{r.get('label', r['metric'])}{LEVEL_NAMES[lvl]}")
    return score, reasons


def curve_score(metrics: dict, curve_cfg: dict) -> tuple[int | None, list[str]]:
    v = metrics.get("value")
    if v is None:
        return None, []
    if v <= 0:
        return YELLOW, ["倒挂中"]
    if metrics.get("inverted_24m"):
        if metrics.get("rise_from_6m_low_bp", 0) >= curve_cfg["steepen_red_bp"]:
            return RED, ["倒挂后快速转陡"]
        return YELLOW, ["近期倒挂后转正"]
    return GREEN, []


def is_stale(as_of: date | None, today: date, stale_days: int) -> bool:
    return as_of is None or (today - as_of).days > stale_days


def score_indicator(ind_cfg: dict, metrics: dict) -> tuple[int | None, list[str]]:
    if ind_cfg.get("kind") == "curve":
        return curve_score(metrics, ind_cfg["curve"])
    return rules_score(metrics, ind_cfg["rules"])
