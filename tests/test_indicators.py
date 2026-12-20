from datetime import date, timedelta

import pytest

from macrodash.indicators import compute_metrics, shift_months, value_at_or_before


def monthly(values, start=date(2024, 1, 1)):
    return [(shift_months(start, i), v) for i, v in enumerate(values)]


def test_shift_months_clamps_day():
    assert shift_months(date(2026, 3, 31), -1) == date(2026, 2, 28)
    assert shift_months(date(2026, 1, 15), -13) == date(2024, 12, 15)


def test_value_at_or_before():
    s = monthly([1, 2, 3])
    assert value_at_or_before(s, date(2024, 2, 15)) == 2
    assert value_at_or_before(s, date(2023, 12, 31)) is None


def test_changes_and_yoy():
    s = monthly([100 + i for i in range(13)])  # 100..112
    m = compute_metrics(s)
    assert m["value"] == 112
    assert m["chg_3m"] == 3 and m["chg_3m_bp"] == 300
    assert m["chg_6m"] == 6
    assert m["yoy"] == pytest.approx(12.0)


def test_missing_history_omits_metric():
    m = compute_metrics(monthly([1.0, 2.0]))
    assert "chg_3m" not in m and "yoy" not in m


def test_claims_pct_above_52w_low():
    start = date(2025, 1, 4)
    vals = [200_000] * 50 + [260_000] * 4
    s = [(start + timedelta(weeks=i), v) for i, v in enumerate(vals)]
    m = compute_metrics(s)
    assert m["avg_4w"] == 260_000
    assert m["pct_above_52w_low"] == pytest.approx(30.0)


def test_curve_flags():
    curve_cfg = {"inversion_lookback_months": 24, "steepen_window_months": 6}
    s = monthly([-0.5] * 10 + [-0.2, 0.1, 0.6])
    m = compute_metrics(s, curve_cfg)
    assert m["inverted_24m"] is True
    assert m["rise_from_6m_low_bp"] == pytest.approx(110)
