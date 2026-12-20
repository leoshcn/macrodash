import copy
from datetime import date, timedelta

import pytest

from macrodash.composite import apply_hysteresis, raw_state, reentry_progress, update_history

DIMS = ("credit", "curve", "labor", "real_rates", "inflation", "fin_conditions")


def dims(**overrides):
    d = {k: 0 for k in DIMS}
    d.update(overrides)
    return d


@pytest.mark.parametrize("scores,expected", [
    (dims(), "green"),
    (dims(curve=1), "green"),                                    # single yellow
    (dims(curve=1, inflation=1), "yellow"),                      # 2 yellow
    (dims(real_rates=2), "yellow"),                              # 1 red
    (dims(credit=2, labor=2), "red"),                            # 2 red
    (dims(curve=2, inflation=2), "red"),                         # 2 red, any dims
    (dims(credit=2, curve=1, inflation=1, real_rates=1), "red"),  # 4 warn + credit red
    (dims(labor=2, curve=1, inflation=1, real_rates=1), "red"),   # 4 warn + labor red
    (dims(inflation=2, curve=1, labor=1, real_rates=1), "yellow"),  # 4 warn but red not credit/labor
    (dims(credit=2, curve=1, inflation=1), "yellow"),            # credit red but only 3 warn
    (dims(credit=None, curve=1), "green"),                       # missing dimension ignored
])
def test_raw_state(cfg, scores, expected):
    assert raw_state(scores, cfg) == expected


def h(day, raw, state=None, credit=0):
    return {"date": (date(2026, 1, 1) + timedelta(days=day)).isoformat(),
            "raw_state": raw, "state": state or raw, "credit": credit}


def test_no_history_uses_raw(cfg):
    assert apply_hysteresis("yellow", [], cfg) == "yellow"


def test_upgrade_immediate(cfg):
    assert apply_hysteresis("red", [h(0, "green")], cfg) == "red"


def test_downgrade_needs_two_refreshes(cfg):
    hist = [h(0, "red")]
    assert apply_hysteresis("yellow", hist, cfg) == "red"          # first lower reading holds
    hist.append(h(1, "yellow", state="red"))
    assert apply_hysteresis("yellow", hist, cfg) == "yellow"       # second confirms


def test_downgrade_steps_to_highest_recent(cfg):
    hist = [h(0, "red"), h(1, "yellow", state="red")]
    assert apply_hysteresis("green", hist, cfg) == "yellow"


def test_downgrade_interrupted(cfg):
    hist = [h(0, "red"), h(1, "red")]
    assert apply_hysteresis("green", hist, cfg) == "red"


def test_downgrade_confirmations_configurable(cfg):
    c = copy.deepcopy(cfg)
    c["composite"]["downgrade_confirmations"] = 3
    hist = [h(0, "red"), h(1, "yellow", state="red")]
    assert apply_hysteresis("yellow", hist, c) == "red"
    hist.append(h(2, "yellow", state="red"))
    assert apply_hysteresis("yellow", hist, c) == "yellow"


def test_update_history_replaces_same_day_and_caps(cfg):
    c = copy.deepcopy(cfg)
    c["composite"]["history_max"] = 3
    hist = [h(i, "green") for i in range(3)]
    out = update_history(hist, h(2, "red"), c)
    assert [x["raw_state"] for x in out] == ["green", "green", "red"]
    out = update_history(out, h(3, "green"), c)
    assert len(out) == 3


def test_reentry_none_without_red(cfg):
    assert reentry_progress([h(0, "green")], date(2026, 1, 1), cfg) is None


def test_reentry_counts_weeks_since_red(cfg):
    hist = [h(0, "red", credit=2)] + [h(d, "yellow", credit=1) for d in range(1, 30)]
    today = date(2026, 1, 1) + timedelta(days=29)
    r = reentry_progress(hist, today, cfg)
    assert r["weeks"] == 4.0 and r["met"] is True


def test_reentry_reset_by_credit_red(cfg):
    hist = [h(0, "red", credit=2), h(1, "yellow", credit=2), h(2, "yellow", credit=1)]
    r = reentry_progress(hist, date(2026, 1, 3), cfg)
    assert r["weeks"] == 0.0 and r["met"] is False
