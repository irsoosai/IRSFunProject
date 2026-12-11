"""Layer 1 tests on synthetic data (no network).

Scenario: steady bull market, a 35% crash with credit + vol stress + tight
financial conditions + narrow breadth, then recovery.
"""
import json

import numpy as np
import pandas as pd
import pytest

from engine import config
from engine.data import load_store
from engine.features import build_weekly_panel, derive
from engine.regime import compute_regime

CRASH = ("2010-01-01", "2010-09-30")


def _synthetic_store(tmp_path):
    rng = np.random.default_rng(7)
    days = pd.bdate_range("2006-01-02", "2014-12-31")
    n = len(days)
    in_crash = (days >= CRASH[0]) & (days <= CRASH[1])
    drift = np.where(in_crash, -0.0025, 0.0005)
    spy = 100 * np.exp(np.cumsum(drift + rng.normal(0, 0.006, n)))

    def ohlc(close):
        o = close * (1 + rng.normal(0, 0.002, n))
        return pd.DataFrame({"open": o, "high": np.maximum(o, close) * 1.003,
                             "low": np.minimum(o, close) * 0.997, "close": close,
                             "volume": 1e6}, index=pd.Index(days, name="date"))

    hyg_drift = np.where(in_crash, -0.0012, 0.0002)
    rsp_drift = np.where(in_crash, -0.0030, 0.0005)
    series = {
        "SPY": spy,
        "QQQ": spy * 1.1,
        "HYG": 50 * np.exp(np.cumsum(hyg_drift + rng.normal(0, 0.002, n))),
        "IEF": 90 * np.exp(np.cumsum(rng.normal(0.0001, 0.002, n))),
        "RSP": 40 * np.exp(np.cumsum(rsp_drift + rng.normal(0, 0.006, n))),
        "VIX": np.where(in_crash, 38.0, 15.0) + rng.normal(0, 0.5, n),
        "VIX3M": np.where(in_crash, 32.0, 18.0) + rng.normal(0, 0.3, n),
    }
    for s, c in series.items():
        ohlc(c).to_csv(tmp_path / f"{s}.csv")
    fridays = pd.date_range("2006-01-06", "2014-12-26", freq="W-FRI")
    crash_w = (fridays >= CRASH[0]) & (fridays <= CRASH[1])
    nfci = pd.DataFrame({"value": np.where(crash_w, 0.6, -0.5)},
                        index=pd.Index(fridays, name="date"))
    nfci.to_csv(tmp_path / "NFCI.csv")
    pd.DataFrame({"value": 2.0}, index=pd.Index(days, name="date")).to_csv(tmp_path / "DTB3.csv")
    return tmp_path


@pytest.fixture
def setup(tmp_path):
    store = _synthetic_store(tmp_path)
    params = config.load_params("1.0.0")
    raw = load_store(store)
    return params, raw


def _regime(raw, params, asof):
    return compute_regime(derive(build_weekly_panel(raw, params, asof)), params)


def test_params_hash_stable():
    a = config.load_params("1.0.0")
    b = config.load_params("1.0.0")
    assert a["_meta"]["sha256"] == b["_meta"]["sha256"]
    assert config.load_params()["_meta"]["sha256"] != a["_meta"]["sha256"]
    assert len(a["_meta"]["sha256"]) == 64


def test_crash_is_risk_off_and_bull_is_risk_on(setup):
    params, raw = setup
    reg = _regime(raw, params, "2014-12-31")
    late_crash = reg.loc["2010-06-01":"2010-09-30", "regime"]
    assert (late_crash == "risk_off").mean() > 0.8, late_crash.value_counts()
    bull = reg.loc["2008-01-01":"2009-10-01", "regime"]
    assert (bull == "risk_on").mean() > 0.8, bull.value_counts()
    assert reg["exposure_cap"].isin([1.0, 0.5, 0.2]).all()


def test_no_lookahead(setup):
    """Regime at week W must be identical whether or not future data exists."""
    params, raw = setup
    full = _regime(raw, params, "2014-12-31")
    for asof in ["2008-03-14", "2010-03-12", "2010-06-18", "2012-11-23"]:
        part = _regime(raw, params, asof)
        common = part.index
        pd.testing.assert_frame_equal(part, full.loc[common], check_dtype=False)
        assert part.index[-1] <= pd.Timestamp(asof)


def test_nfci_publication_lag(setup):
    params, raw = setup
    panel = build_weekly_panel(raw, params, "2014-12-31")
    raw_first = raw["NFCI"].index[raw["NFCI"]["value"] > 0][0]
    used_first = panel.index[panel["NFCI"] > 0][0]
    assert used_first == raw_first + pd.Timedelta(weeks=1)


def test_latest_nfci_release_is_used(setup):
    """The newest NFCI print must reach the panel one week later, not be dropped."""
    params, raw = setup
    raw["NFCI"] = raw["NFCI"].copy()
    raw["NFCI"].iloc[-1, 0] = 1.2345
    last_obs = raw["NFCI"].index[-1]
    asof = last_obs + pd.Timedelta(weeks=1)
    panel = build_weekly_panel(raw, params, asof)
    assert panel.index[-1] == asof
    assert panel["NFCI"].iloc[-1] == raw["NFCI"]["value"].iloc[-1]


def test_missing_factor_votes_neutral(setup):
    params, raw = setup
    raw = {k: v for k, v in raw.items() if k != "VIX3M"}
    reg = _regime(raw, params, "2014-12-31")
    assert (reg["v_vol_structure"] == 0).all()
    assert (reg["factors_missing"] >= 1).all()


def test_disabled_factor_removed(setup):
    params, raw = setup
    params = json.loads(json.dumps(params))
    params["regime"]["factors"]["breadth"]["enabled"] = False
    reg = _regime(raw, params, "2014-12-31")
    assert "v_breadth" not in reg.columns
