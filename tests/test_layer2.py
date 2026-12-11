"""Layer 2 tests: signals, rotation, band, sizing (synthetic data, no network)."""
import numpy as np
import pandas as pd
import pytest

from engine import config
from engine.data import load_store
from engine.features import build_weekly_panel, derive
from engine.regime import compute_regime
from engine.signals import apply_band, compute_targets
from engine.sizing import size_variant
from tests.test_layer1 import _synthetic_store

SYMS = ["SPY", "QQQ"]


@pytest.fixture
def ctx(tmp_path):
    raw = load_store(_synthetic_store(tmp_path))
    params = config.load_params("1.1.0")
    return params, raw


def _run(raw, params, asof="2014-12-31"):
    panel = build_weekly_panel(raw, params, asof)
    reg = compute_regime(derive(panel), params)
    return panel, reg, compute_targets(panel, reg, params)


def test_targets_bounded_by_cap(ctx):
    params, raw = ctx
    _, reg, tg = _run(raw, params)
    assert (tg["target_total"] <= reg["exposure_cap"] + 1e-9).all()
    assert (tg[[f"target_{s}" for s in SYMS]] >= 0).all().all()


def test_crash_goes_to_near_zero(ctx):
    params, raw = ctx
    _, _, tg = _run(raw, params)
    assert tg.loc["2010-05-01":"2010-09-30", "target_total"].max() <= 0.2 * 0.5 + 1e-9


def test_pullback_only_in_risk_on(ctx):
    params, raw = ctx
    _, reg, tg = _run(raw, params)
    for s in SYMS:
        hits = tg[f"pullback_{s}"] == 1
        assert (reg.loc[hits, "regime"] == "risk_on").all()


def test_no_lookahead_targets(ctx):
    params, raw = ctx
    _, _, full = _run(raw, params)
    for asof in ["2009-06-12", "2010-04-16", "2011-08-19"]:
        _, _, part = _run(raw, params, asof)
        pd.testing.assert_frame_equal(part, full.loc[part.index], check_dtype=False)


def test_rotation_tilts_to_leader(ctx):
    params, raw = ctx
    raw = dict(raw)
    q = raw["QQQ"].copy()
    growth = np.exp(np.linspace(0, 0.6, len(q)))
    for c in ["open", "high", "low", "close"]:
        q[c] = q[c] * growth
    raw["QQQ"] = q
    _, _, tg = _run(raw, params)
    bull = tg.loc["2008-01-01":"2009-10-01"]
    assert (bull["share_QQQ"] == 0.7).mean() > 0.9


def test_unused_share_reallocated(ctx):
    params, raw = ctx
    raw = dict(raw)
    q = raw["QQQ"].copy()
    slump = np.ones(len(q))
    m = (q.index >= "2012-01-01") & (q.index <= "2012-12-31")
    slump[m] = np.exp(np.linspace(0, -0.4, m.sum()))
    slump[q.index > "2012-12-31"] = slump[m][-1]
    for c in ["open", "high", "low", "close"]:
        q[c] = q[c] * slump
    raw["QQQ"] = q
    _, reg, tg = _run(raw, params)
    one_off = (tg["score_SPY"] > 0) & (tg["score_QQQ"] == 0)
    assert one_off.sum() >= 5
    r = tg[one_off]
    exp = reg.loc[one_off, "exposure_cap"] * r["score_SPY"]
    assert np.allclose(r["target_SPY"], exp)
    assert (r["target_QQQ"] == 0).all()


def test_band_holds_small_changes_and_honors_exits():
    idx = pd.date_range("2020-01-03", periods=5, freq="W-FRI")
    t = pd.DataFrame({"target_SPY": [0.50, 0.53, 0.60, 0.02, 0.0],
                      "target_QQQ": [0.0, 0.0, 0.0, 0.0, 0.0]}, index=idx)
    h = apply_band(t, SYMS, 0.05)
    assert h["held_SPY"].tolist() == [0.50, 0.50, 0.60, 0.02, 0.0]


def test_band_exit_from_small_position():
    idx = pd.date_range("2020-01-03", periods=2, freq="W-FRI")
    t = pd.DataFrame({"target_SPY": [0.03, 0.0], "target_QQQ": [0.0, 0.0]}, index=idx)
    h = apply_band(t, SYMS, 0.05, start_held={"SPY": 0.03, "QQQ": 0.0})
    assert h["held_SPY"].iloc[-1] == 0.0


def test_sizing_variants():
    vp = config.load_params("1.1.0")["vehicles"]
    w = {"SPY": 0.5, "QQQ": 0.3}
    px = {"SPY": 700.0, "QQQ": 600.0}
    mes = size_variant("mes", w, px, 100_000, vp)
    assert mes["positions"]["MES"]["contract_notional"] == 35_000
    assert mes["positions"]["MES"]["contracts"] == 1
    assert mes["positions"]["QQQ"]["shares"] == 50
    etf = size_variant("etf", w, px, 100_000, vp)
    assert etf["positions"]["SPY"]["shares"] == 71
    assert etf["mes_equivalent_contracts"] == pytest.approx(1.43, abs=0.01)
    for v in (mes, etf):
        for s in w:
            assert v["effective_weight"][s] <= w[s] + 1e-12


def test_blend_modes(ctx):
    import copy
    params, raw = ctx
    _, _, w = _run(raw, params)
    p2 = copy.deepcopy(params)
    p2["signals"]["blend"]["mode"] = "additive_capped"
    _, _, a = _run(raw, p2)
    assert w["score_SPY"].max() <= 1.0 and a["score_SPY"].max() <= 1.0
    full_trend = a["trend_SPY"] == 1.0
    assert (a.loc[full_trend, "score_SPY"] == 1.0).all()
    assert (w.loc[full_trend & (w["pullback_SPY"] == 0), "score_SPY"] == 0.7).all()
