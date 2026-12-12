"""Layer 4 tests: holdout lock, holdout isolation, report structure (synthetic data)."""
import copy

import pytest

from engine import config
from engine.backtest import run_backtest, to_markdown
from engine.data import load_store
from tests.test_layer1 import _synthetic_store


@pytest.fixture
def ctx(tmp_path):
    p = copy.deepcopy(config.load_params("1.3.0"))
    p["validation"]["holdout_start"] = "2013-01-01"
    return p, load_store(_synthetic_store(tmp_path))


def test_holdout_locked_refuses(ctx):
    params, raw = ctx
    with pytest.raises(SystemExit):
        run_backtest(raw, params, holdout=True, quick=True)


def test_holdout_data_cannot_leak(ctx):
    params, raw = ctx
    a, _ = run_backtest(raw, params, quick=True)
    poisoned = {}
    for k, df in raw.items():
        d = df.copy()
        m = d.index >= "2013-01-01"
        d.loc[m] = d.loc[m] * 0 + 1e6  # garbage after holdout start
        poisoned[k] = d
    b, _ = run_backtest(poisoned, params, quick=True)
    assert a["headline"] == b["headline"]
    assert a["period"]["end"] < "2013-01-01"


def test_report_structure(ctx):
    params, raw = ctx
    rep, curves = run_backtest(raw, params, quick=True)
    assert rep["verdict"] in ("PASS", "FAIL")
    assert len(rep["checklist"]) == 6
    assert set(rep["headline"]) == {"etf", "mes", "spy_buy_hold", "spy_matched_exposure"}
    assert set(rep["ablations"]) >= {"no_regime", "no_stops", "no_kill_switch"}
    assert len(rep["blend_modes"]) == 2
    assert {"equity_etf", "equity_mes", "equity_spy_buy_hold"} <= set(curves.columns)
    md = to_markdown(rep)
    assert "## Verdict" in md and "## Ablations" in md
    md.encode("ascii")


def test_unlocked_holdout_runs(ctx):
    params, raw = ctx
    params["validation"]["holdout_locked"] = False
    with pytest.raises(SystemExit):
        run_backtest(raw, params, holdout=True, quick=True)  # no criteria yet
    params["backtest"]["holdout_criteria"] = {"max_dd_floor": -0.25, "sharpe_min": 0.36, "cagr_above_cash": True}
    rep, _ = run_backtest(raw, params, holdout=True, quick=True)
    assert rep["period"]["holdout_included"] is True
    assert rep["period"]["end"] > "2013-01-01"


def test_holdout_section(ctx):
    params, raw = ctx
    params["validation"]["holdout_locked"] = False
    params["backtest"]["holdout_criteria"] = {"max_dd_floor": -0.25, "sharpe_min": 0.36, "cagr_above_cash": True}
    rep, _ = run_backtest(raw, params, holdout=True, quick=True)
    ho = rep["holdout"]
    assert ho["start"] >= "2013-01-01"
    assert len(ho["checklist"]) == 3 and ho["verdict"] in ("PASS", "FAIL")
    md = to_markdown(rep)
    assert "## HOLDOUT" in md
    md.encode("ascii")
