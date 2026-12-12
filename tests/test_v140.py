"""v1.4.0: regime overlay, regime-timing random benchmark, matched-exposure benchmark."""
import copy

import numpy as np
import pytest

from engine import config
from engine.backtest import run_backtest
from engine.data import load_store
from engine.pipeline import build
from tests.test_layer1 import _synthetic_store

END = "2014-12-31"


@pytest.fixture
def ctx(tmp_path):
    return config.load_params("1.4.0"), load_store(_synthetic_store(tmp_path))


def test_overlay_targets_are_half_cap(ctx):
    params, raw = ctx
    res = build(raw, params, END)
    tg, reg = res["tg"], res["reg"]
    ok = tg["score_SPY"].notna() & tg["score_QQQ"].notna()
    assert (tg.loc[ok, "score_SPY"] == 1.0).all()
    assert np.allclose(tg.loc[ok, "target_SPY"], reg.loc[ok, "exposure_cap"] * 0.5)
    assert np.allclose(tg.loc[ok, "target_QQQ"], reg.loc[ok, "exposure_cap"] * 0.5)


def test_overlay_more_exposed_than_signals(ctx):
    params, raw = ctx
    old = config.load_params("1.3.0")
    a = build(raw, params, END)["sims"]["etf"][0]
    b = build(raw, old, END)["sims"]["etf"][0]
    ea = (a["w_SPY"] + a["w_QQQ"]).mean()
    eb = (b["w_SPY"] + b["w_QQQ"]).mean()
    assert ea > eb


def test_backtest_regime_scramble_and_matched_benchmark(ctx):
    params, raw = ctx
    params = copy.deepcopy(params)
    params["validation"]["holdout_start"] = "2013-01-01"
    rep, _ = run_backtest(raw, params, quick=True)
    assert rep["random_timing"]["scrambled"] == "regime"
    m = rep["headline"]["spy_matched_exposure"]
    assert m["avg_exposure"] == pytest.approx(rep["headline"]["etf"]["avg_exposure"])
    assert rep["blend_modes"] == {}
    assert not any(p.startswith(("signals.", "rotation.")) for p, _ in params["backtest"]["sensitivity_params"])
