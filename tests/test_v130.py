"""v1.3.0 fixes: trailing stop, MES rounding on account capital, held-only stop list."""
import copy
import math

import pandas as pd
import pytest

from engine import config
from engine.data import load_store
from engine.pipeline import build
from tests.test_layer1 import _synthetic_store

END = "2014-12-31"


@pytest.fixture
def ctx(tmp_path):
    return config.load_params("1.3.0"), load_store(_synthetic_store(tmp_path))


def test_trailing_fires_more_than_fixed(ctx):
    params, raw = ctx
    fixed = copy.deepcopy(params)
    fixed["risk"]["stop_type"] = "fixed"
    n_trail = sum(e["event"] == "stop" for e in build(raw, params, END)["sims"]["etf"][1])
    n_fixed = sum(e["event"] == "stop" for e in build(raw, fixed, END)["sims"]["etf"][1])
    assert n_trail >= n_fixed
    assert n_trail > 0


def test_trailing_stop_never_moves_down(ctx):
    params, raw = ctx
    res = build(raw, params, END)
    stops = []
    for asof in pd.date_range("2008-01-04", "2009-12-25", freq="W-FRI")[::3]:
        p = build(raw, params, asof)["sims"]["etf"][2]
        stops.append((asof, p["held_now"].get("SPY", 0), p["stops_now"].get("SPY")))
    prev = None
    for asof, held, st in stops:
        if held > 0 and st is not None:
            if prev is not None:
                assert st >= prev - 1e-9, (asof, st, prev)
            prev = st
        else:
            prev = None


def test_stop_list_only_for_open_positions(ctx):
    params, raw = ctx
    for v in ("etf", "mes"):
        pend = build(raw, params, END)["sims"][v][2]
        for s in pend["stops_now"]:
            assert pend["held_now"][s] > 0


def test_mes_contracts_sized_on_account_capital(ctx):
    params, raw = ctx
    params = copy.deepcopy(params)
    params["account"]["capital_usd"] = 20_000  # model equity differs from account
    res = build(raw, params, END)
    h = res["sims"]["mes"][0]
    panel = res["panel"]
    for wk, r in h.dropna(subset=["mes_contracts"]).iloc[::25].iterrows():
        notional = float(panel["SPY_close"].loc[r["decision_week"]]) * 50
        if r["mes_contracts"] > 0 and not r["stopped"]:
            assert r["w_SPY"] == pytest.approx(r["mes_contracts"] * notional / 20_000)
        assert r["mes_contracts"] == math.floor(r["mes_contracts"])
