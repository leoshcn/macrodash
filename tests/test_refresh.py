"""End-to-end over fixtures: snapshot shape, stale handling, config-driven results."""
import copy
from datetime import date
from pathlib import Path

from macrodash import fred
from macrodash.refresh import build_snapshot

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 18)


def load_all(cfg):
    return {i["series"]: fred.load_fixture(FIXTURES, i["series"]) for i in cfg["indicators"].values()}


def find(snap, ind_id):
    for d in snap["dimensions"]:
        for i in d["indicators"]:
            if i["id"] == ind_id:
                return d, i
    raise KeyError(ind_id)


def test_fixture_snapshot_is_yellow(cfg):
    snap = build_snapshot(cfg, load_all(cfg), {}, TODAY, None)
    assert snap["state"] == "yellow"
    assert len(snap["dimensions"]) == 6
    assert set(snap["actions"]) == {"green", "yellow", "red"}
    assert "70%" in snap["actions"]["red"]["items"][0]       # placeholders filled
    assert snap["history"][-1]["date"] == TODAY.isoformat()
    for d in snap["dimensions"]:
        assert d["score"] is not None


def test_stale_series_excluded(cfg):
    series = load_all(cfg)
    series["BAMLH0A0HYM2"] = series["BAMLH0A0HYM2"][:-200]   # last obs months ago
    snap = build_snapshot(cfg, series, {}, TODAY, None)
    dim, ind = find(snap, "hy_oas")
    assert ind["stale"] and ind["score"] is None and dim["score"] is None
    assert "信用" in snap["missing_dimensions"]


def test_failed_fetch_marked(cfg):
    series = load_all(cfg)
    del series["NFCI"]
    snap = build_snapshot(cfg, series, {"NFCI": "boom"}, TODAY, None)
    _, ind = find(snap, "nfci")
    assert ind["stale"] and ind["error"] == "boom"


def test_threshold_change_changes_result(cfg):
    c = copy.deepcopy(cfg)
    c["indicators"]["hy_oas"]["rules"][0]["red"] = 2.0       # HY OAS ~3.1 now Red
    c["indicators"]["sahm"]["rules"][0]["red"] = 0.2         # Sahm ~0.37 now Red
    snap = build_snapshot(c, load_all(c), {}, TODAY, None)
    assert snap["state"] == "red"


def test_hysteresis_uses_previous_snapshot(cfg):
    prev = {"history": [{"date": "2026-12-17", "raw_state": "red", "state": "red", "credit": 2}]}
    snap = build_snapshot(cfg, load_all(cfg), {}, TODAY, prev)
    assert snap["raw_state"] == "yellow" and snap["state"] == "red"
    assert "降级待确认" in snap["reason"]
