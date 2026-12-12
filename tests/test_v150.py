"""v1.5.0: pure risk overlay, SPY-MA kill-switch resume, exposure-shift random benchmark."""
import copy

import numpy as np
import pandas as pd
import pytest

from engine import config
from engine.backtest import run_backtest
from engine.data import load_store
from engine.pipeline import build
from tests.test_layer1 import _synthetic_store
from tests.test_layer3 import _shock

END = "2014-12-31"


@pytest.fixture
def ctx(tmp_path):
    return config.load_params("1.5.0"), load_store(_synthetic_store(tmp_path))


def test_regime_does_not_change_exposure(ctx):
    params, raw = ctx
    res = build(raw, params, END)
    tg = res["tg"]
    ok = tg["score_SPY"].notna() & tg["score_QQQ"].notna()
    assert np.allclose(tg.loc[ok, "target_SPY"], 0.5)
    assert np.allclose(tg.loc[ok, "target_QQQ"], 0.5)
    assert set(res["reg"]["regime"]) >= {"risk_off", "risk_on"}  # still computed for display


def test_kill_resume_uses_spy_ma(ctx):
    params, raw = ctx
    params = copy.deepcopy(params)
    params["risk"]["stop_atr_mult"] = 50
    for s in ["SPY", "QQQ", "RSP"]:
        raw = _shock(raw, s, "2008-06-11", 0.70)
    res = build(raw, params, END)
    h, ev, _ = res["sims"]["etf"]
    kinds = [e["event"] for e in ev]
    assert "kill_switch" in kinds and "resume" in kinds
    r = pd.Timestamp(next(e for e in ev if e["event"] == "resume")["week"])
    c = res["panel"]["SPY_close"]
    ma = c.rolling(40, min_periods=40).mean()
    assert c.loc[r] > ma.loc[r]


def test_exposure_shift_benchmark(ctx):
    params, raw = ctx
    params = copy.deepcopy(params)
    params["validation"]["holdout_start"] = "2013-01-01"
    rep, _ = run_backtest(raw, params, quick=True)
    rt = rep["random_timing"]
    assert rt["scrambled"] == "exposure"
    assert 0 <= rt["percentile_of_strategy"] <= 100
    assert abs(rt["strategy_sharpe_reconstructed"] - rt["strategy_sharpe"]) < 0.5
    assert all(p.startswith(("risk.", "rebalance.")) for p, _ in params["backtest"]["sensitivity_params"])
