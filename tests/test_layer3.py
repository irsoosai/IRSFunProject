"""Layer 3 tests: vol scaling, stops, cooldown, kill switch, costs, cash, MES margin."""
import copy

import numpy as np
import pandas as pd
import pytest

from engine import config
from engine.data import load_store
from engine.pipeline import build
from engine.risk import vol_scale
from engine.run import _orders
from tests.test_layer1 import _synthetic_store

END = "2014-12-31"


@pytest.fixture
def ctx(tmp_path):
    return config.load_params("1.2.0"), load_store(_synthetic_store(tmp_path))


def _shock(raw, sym, date, factor):
    """Permanent price gap on `date` (all prices from that day on scaled by factor)."""
    raw = dict(raw)
    d = raw[sym].copy()
    m = d.index >= date
    for c in ["open", "high", "low", "close"]:
        d.loc[m, c] = d.loc[m, c] * factor
    raw[sym] = d
    return raw


def test_vol_scale_only_cuts():
    p = {"vol_target_annual": 0.12, "max_scale": 1.0}
    calm = pd.Series({"cov_SPY_SPY": 0.10**2, "cov_SPY_QQQ": 0.009, "cov_QQQ_QQQ": 0.12**2})
    wild = calm * 9  # 3x vol
    w = {"SPY": 0.5, "QQQ": 0.5}
    assert vol_scale(w, calm, p) == 1.0
    s = vol_scale(w, wild, p)
    assert 0 < s < 1
    pv = np.sqrt(0.25 * wild["cov_SPY_SPY"] + 0.25 * wild["cov_QQQ_QQQ"] + 0.5 * wild["cov_SPY_QQQ"])
    assert s == pytest.approx(0.12 / pv)
    assert vol_scale(w, calm.replace(0.10**2, np.nan), p) == 0.0


def test_weights_never_exceed_one_and_respect_cap(ctx):
    params, raw = ctx
    for v, (h, _, _) in build(raw, params, END)["sims"].items():
        tot = h["w_SPY"] + h["w_QQQ"]
        assert (tot <= 1.0 + 1e-9).all()
        assert (h["w_QQQ"] <= h["target_QQQ"] + 0.05 + 1e-9).all()
        if v == "mes":
            assert (h["w_SPY"] <= h["target_SPY"] + 1e-9).all()  # floor of scaled target


def test_no_lookahead_sim(ctx):
    params, raw = ctx
    full = build(raw, params, END)["sims"]["etf"][0]
    for asof in ["2009-05-15", "2011-03-18"]:
        part = build(raw, params, asof)["sims"]["etf"][0]
        common = part.index[:-1]  # last row ends at close instead of next open
        pd.testing.assert_frame_equal(part.loc[common], full.loc[common], check_dtype=False)


def test_stop_fires_and_cooldown_blocks_reentry(ctx):
    params, raw = ctx
    raw = _shock(raw, "SPY", "2008-06-11", 0.90)
    raw = _shock(raw, "RSP", "2008-06-11", 0.90)
    res = build(raw, params, END)
    h, ev, _ = res["sims"]["etf"]
    stops = [e for e in ev if e["event"] == "stop" and e["symbol"] == "SPY"]
    assert stops, ev[:5]
    wk = pd.Timestamp(stops[0]["week"])
    assert stops[0]["fill"] <= stops[0]["stop"] + 1e-9
    after = h.loc[h.index > wk, "w_SPY"].iloc[:params["risk"]["stop_cooldown_weeks"]]
    assert (after == 0).all()


def test_kill_switch_fires_and_resumes(ctx):
    params, raw = ctx
    params = copy.deepcopy(params)
    params["risk"]["stop_atr_mult"] = 50  # disable stops so the shock hits equity
    for s in ["SPY", "QQQ", "RSP"]:
        raw = _shock(raw, s, "2008-06-11", 0.55)  # ~35% exposure x 45% gap > 12% limit
    h, ev, _ = build(raw, params, END)["sims"]["etf"]
    kinds = [e["event"] for e in ev]
    assert "kill_switch" in kinds
    k = pd.Timestamp(next(e for e in ev if e["event"] == "kill_switch")["week"])
    nxt = h.loc[h.index > k].iloc[:params["risk"]["kill_switch"]["min_weeks_off"]]
    assert ((nxt["w_SPY"] + nxt["w_QQQ"]) == 0).all()
    assert "resume" in kinds
    assert kinds.index("resume") > kinds.index("kill_switch")


def test_costs_reduce_equity(ctx):
    params, raw = ctx
    free = copy.deepcopy(params)
    free["costs"] = {"etf_bps_per_side": 0, "mes_bps_per_side": 0}
    a = build(raw, params, END)["sims"]["etf"][0]["equity"].iloc[-1]
    b = build(raw, free, END)["sims"]["etf"][0]["equity"].iloc[-1]
    assert a < b


def test_cash_earns_when_flat(ctx):
    params, raw = ctx
    h = build(raw, params, END)["sims"]["etf"][0]
    flat = h[((h["w_SPY"] + h["w_QQQ"]) == 0) & (h["cost"] == 0)]
    assert len(flat) > 5
    wk = (1.02) ** (1 / 52) - 1
    assert np.allclose(flat["ret"], wk, atol=1e-9)


def test_mes_contracts_integer_and_margin(ctx):
    params, raw = ctx
    res = build(raw, params, END)
    h, _, pend = res["sims"]["mes"]
    c = h["mes_contracts"].dropna()
    assert (c == c.round()).all() and (c >= 0).all()
    prices = {s: float(res["panel"][f"{s}_close"].iloc[-1]) for s in ["SPY", "QQQ"]}
    o = _orders(pend, prices, params, "mes")
    n = o["positions"]["MES"]["contracts"]
    assert o["mes_margin_usd"] == n * 2767
    assert o["free_cash_usd"] <= params["account"]["capital_usd"]


def test_mes_orders_round_once_on_account_capital(ctx):
    import math
    params, raw = ctx
    res = build(raw, params, END)
    pend = res["sims"]["mes"][2]
    prices = {s: float(res["panel"][f"{s}_close"].iloc[-1]) for s in ["SPY", "QQQ"]}
    o = _orders(pend, prices, params, "mes")
    notional = prices["SPY"] * 50
    exp = math.floor(pend["weights_unrounded"]["SPY"] * params["account"]["capital_usd"] / notional)
    assert o["positions"]["MES"]["contracts"] == exp
