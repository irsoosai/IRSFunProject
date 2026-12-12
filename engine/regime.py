"""Regime layer: five independent factor votes (-1/0/+1) -> score -> bucket -> exposure cap.

A factor with missing input votes 0 (neutral) and is flagged, so data gaps can
never push the system to an extreme.
"""
import numpy as np
import pandas as pd


def _vote(bull: pd.Series, bear: pd.Series, valid: pd.Series) -> pd.Series:
    v = pd.Series(0, index=bull.index, dtype="int64")
    v[bull.fillna(False).astype(bool)] = 1
    v[bear.fillna(False).astype(bool)] = -1
    v[~valid] = 0
    return v


def factor_trend(f, p):
    ma = f["spy"].rolling(p["ma_weeks"], min_periods=p["ma_weeks"]).mean()
    slope = ma - ma.shift(p["slope_lookback_weeks"])
    valid = ma.notna() & slope.notna()
    return _vote((f["spy"] > ma) & (slope > 0), (f["spy"] < ma) & (slope < 0), valid)


def factor_vol_structure(f, p):
    x = f["vix_term"]
    return _vote(x < p["calm_below"], x > p["stress_above"], x.notna())


def factor_credit(f, p):
    roc = f["credit"] / f["credit"].shift(p["roc_weeks"]) - 1
    return _vote(roc > p["bull_above"], roc < p["bear_below"], roc.notna())


def factor_fin_conditions(f, p):
    lvl = f["nfci"]
    chg = lvl - lvl.shift(p["chg_weeks"])
    valid = lvl.notna() & chg.notna()
    bull = (lvl < 0) & (chg <= 0)
    bear = (lvl > p["bear_level_above"]) | (chg > p["bear_chg_above"])
    return _vote(bull & ~bear, bear, valid)


def factor_breadth(f, p):
    ma = f["breadth"].rolling(p["ma_weeks"], min_periods=p["ma_weeks"]).mean()
    gap = f["breadth"] / ma - 1
    return _vote(gap > 0, gap < p["bear_gap_below"], gap.notna())


FACTORS = {
    "trend": factor_trend,
    "vol_structure": factor_vol_structure,
    "credit": factor_credit,
    "fin_conditions": factor_fin_conditions,
    "breadth": factor_breadth,
}


def compute_regime(feat: pd.DataFrame, params: dict) -> pd.DataFrame:
    rp = params["regime"]
    out = pd.DataFrame(index=feat.index)
    active = []
    for name, fn in FACTORS.items():
        cfg = rp["factors"][name]
        if not cfg.get("enabled", True):
            continue
        out[f"v_{name}"] = fn(feat, cfg)
        active.append(name)
    out["score"] = out[[f"v_{n}" for n in active]].sum(axis=1)
    out = apply_buckets(out, params)
    out["factors_missing"] = _missing_count(feat, out.index)
    return out


def _missing_count(feat, idx):
    need = ["spy", "vix_term", "credit", "nfci", "breadth"]
    have = [c for c in need if c in feat]
    return feat.reindex(idx)[have].isna().sum(axis=1).astype(int)


def apply_buckets(out: pd.DataFrame, params: dict) -> pd.DataFrame:
    """score -> regime label -> exposure cap (also used by the random-timing benchmark)."""
    rp = params["regime"]
    b = rp["buckets"]
    out = out.copy()
    out["regime"] = np.where(out["score"] >= b["risk_on_min_score"], "risk_on",
                             np.where(out["score"] <= b["risk_off_max_score"], "risk_off", "neutral"))
    out["exposure_cap"] = out["regime"].map(rp["exposure_cap"]).astype(float)
    return out
