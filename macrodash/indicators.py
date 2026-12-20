"""Pure functions: raw observations -> derived metrics."""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from statistics import mean

Series = list[tuple[date, float]]


def shift_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def value_at_or_before(series: Series, target: date) -> float | None:
    found = None
    for d, v in series:
        if d <= target:
            found = v
        else:
            break
    return found


def window(series: Series, start: date, end: date) -> list[float]:
    return [v for d, v in series if start <= d <= end]


def rolling_mean(series: Series, n: int) -> Series:
    return [(series[i][0], mean(v for _, v in series[i - n + 1:i + 1]))
            for i in range(n - 1, len(series))]


def compute_metrics(series: Series, curve_cfg: dict | None = None) -> dict[str, float | bool]:
    """Compute every metric the scoring rules may reference. Missing history -> metric omitted."""
    if not series:
        return {}
    last_d, last_v = series[-1]
    m: dict[str, float | bool] = {"value": last_v}

    for months, key in ((3, "chg_3m"), (6, "chg_6m")):
        past = value_at_or_before(series, shift_months(last_d, -months))
        if past is not None:
            m[key] = last_v - past
            m[key + "_bp"] = (last_v - past) * 100

    past12 = value_at_or_before(series, shift_months(last_d, -12))
    if past12:
        m["yoy"] = (last_v / past12 - 1) * 100

    if len(series) >= 4:
        avg4 = rolling_mean(series, 4)
        m["avg_4w"] = avg4[-1][1]
        lows = window(avg4, last_d - timedelta(weeks=52), last_d)
        if lows and min(lows) > 0:
            m["pct_above_52w_low"] = (avg4[-1][1] / min(lows) - 1) * 100

    if curve_cfg:
        lb = window(series, shift_months(last_d, -curve_cfg["inversion_lookback_months"]), last_d)
        m["inverted_24m"] = any(v < 0 for v in lb)
        w = window(series, shift_months(last_d, -curve_cfg["steepen_window_months"]), last_d)
        m["rise_from_6m_low_bp"] = (last_v - min(w)) * 100

    return m
