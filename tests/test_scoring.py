"""Boundary tests for every indicator, using the real config.yaml thresholds."""
from datetime import date

import pytest

from macrodash.scoring import GREEN, RED, YELLOW, is_stale, score_indicator


def score(cfg, ind_id, **metrics):
    return score_indicator(cfg["indicators"][ind_id], metrics)[0]


@pytest.mark.parametrize("value,chg,expected", [
    (4.49, 0, GREEN), (4.5, 0, YELLOW), (5.99, 0, YELLOW), (6.0, 0, RED),
    (3.0, 99, GREEN), (3.0, 100, YELLOW), (3.0, 199, YELLOW), (3.0, 200, RED),
])
def test_hy_oas(cfg, value, chg, expected):
    assert score(cfg, "hy_oas", value=value, chg_3m_bp=chg) == expected


@pytest.mark.parametrize("value,expected", [(0.29, GREEN), (0.30, YELLOW), (0.49, YELLOW), (0.50, RED)])
def test_sahm(cfg, value, expected):
    assert score(cfg, "sahm", value=value) == expected


@pytest.mark.parametrize("pct,expected", [(14.9, GREEN), (15, YELLOW), (29.9, YELLOW), (30, RED)])
def test_claims(cfg, pct, expected):
    assert score(cfg, "claims", pct_above_52w_low=pct) == expected


@pytest.mark.parametrize("bp,expected", [(74, GREEN), (75, YELLOW), (124, YELLOW), (125, RED), (-200, GREEN)])
def test_real_rates(cfg, bp, expected):
    assert score(cfg, "real_10y", chg_6m_bp=bp) == expected


@pytest.mark.parametrize("yoy,expected", [(2.74, GREEN), (2.75, YELLOW), (3.5, YELLOW), (3.51, RED)])
def test_core_pce(cfg, yoy, expected):
    assert score(cfg, "core_pce", yoy=yoy) == expected


@pytest.mark.parametrize("value,chg,expected", [
    (-0.21, 0, GREEN), (-0.20, 0, YELLOW), (0.0, 0, YELLOW), (0.01, 0, RED),
    (-0.5, 0.24, GREEN), (-0.5, 0.25, YELLOW),
])
def test_nfci(cfg, value, chg, expected):
    assert score(cfg, "nfci", value=value, chg_3m=chg) == expected


@pytest.mark.parametrize("value,inverted,rise,expected", [
    (0.5, False, 0, GREEN),
    (-0.1, True, 0, YELLOW),
    (0.0, False, 0, YELLOW),     # at zero counts as inverted (worse band)
    (0.3, True, 74, YELLOW),     # post-inversion window, not steep enough
    (0.3, True, 75, RED),        # un-inversion with rapid steepening
    (1.0, False, 200, GREEN),    # steepening without prior inversion is fine
])
def test_curve(cfg, value, inverted, rise, expected):
    assert score(cfg, "curve_10y3m", value=value, inverted_24m=inverted, rise_from_6m_low_bp=rise) == expected


def test_no_metrics_gives_none(cfg):
    assert score(cfg, "hy_oas") is None


def test_staleness():
    today = date(2026, 12, 20)
    assert not is_stale(date(2026, 12, 10), today, 10)
    assert is_stale(date(2026, 12, 9), today, 10)
    assert is_stale(None, today, 10)
