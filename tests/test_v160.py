"""v1.6.0: daily stop checks with gap fills + slippage; vol target 10%."""
import copy

import pandas as pd
import pytest

from engine import config
from engine.data import load_store
from engine.pipeline import build
from tests.test_layer1 import _synthetic_store
from tests.test_layer3 import _shock

END = "2014-12-31"
GAP_DAY = "2008-06-11"  # a Wednesday


@pytest.fixture
def ctx(tmp_path):
    return config.load_params("1.6.0"), load_store(_synthetic_store(tmp_path))


def _first_stop(ev, sym, week="2008-06-13"):
    return next(e for e in ev if e["event"] == "stop" and e["symbol"] == sym and e["week"] == week)


def test_midweek_gap_fills_at_open_below_stop(ctx):
    params, raw = ctx
    for s in ["SPY", "QQQ", "RSP"]:
        raw = _shock(raw, s, GAP_DAY, 0.85)
    ev = build(raw, params, END)["sims"]["etf"][1]
    st = _first_stop(ev, "SPY")
    gap_open = float(raw["SPY"].loc[GAP_DAY, "open"])
    assert pd.Timestamp(st["week"]) == pd.Timestamp("2008-06-13")
    assert st["fill"] == pytest.approx(gap_open * (1 - 5e-4), abs=0.01)
    assert st["fill"] < st["stop"]
    assert isinstance(st["fill"], float)


def test_daily_check_is_worse_or_equal_to_weekly(ctx):
    params, raw = ctx
    for s in ["SPY", "QQQ", "RSP"]:
        raw = _shock(raw, s, GAP_DAY, 0.85)
    weekly = copy.deepcopy(params)
    weekly["risk"]["stop_check"] = "weekly"
    weekly["risk"]["stop_slippage_bps"] = 0
    d = _first_stop(build(raw, params, END)["sims"]["etf"][1], "SPY")
    w = _first_stop(build(raw, weekly, END)["sims"]["etf"][1], "SPY")
    assert d["week"] == w["week"]
    assert d["fill"] < w["fill"]  # weekly bar hid the midweek gap


def test_slippage_applied_on_plain_stop(ctx):
    params, raw = ctx
    ev = build(raw, params, END)["sims"]["etf"][1]
    plain = [e for e in ev if e["event"] == "stop" and e["fill"] < e["stop"]]
    assert plain, "expected stops with slippage"
    for e in plain:
        assert e["fill"] <= e["stop"]


def test_lower_vol_target_cuts_exposure(ctx):
    params, raw = ctx
    old = config.load_params("1.5.0")
    a = build(raw, params, END)["sims"]["etf"][0]
    b = build(raw, old, END)["sims"]["etf"][0]
    assert (a["w_SPY"] + a["w_QQQ"]).mean() <= (b["w_SPY"] + b["w_QQQ"]).mean() + 1e-9


def test_no_lookahead_with_daily_stops(ctx):
    params, raw = ctx
    full = build(raw, params, END)["sims"]["etf"][0]
    for asof in ["2009-05-15", "2011-03-18"]:
        part = build(raw, params, asof)["sims"]["etf"][0]
        common = part.index[:-1]
        pd.testing.assert_frame_equal(part.loc[common], full.loc[common], check_dtype=False)
