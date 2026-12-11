"""Layer 3 inputs: portfolio volatility, weekly ATR, cash yield. All point-in-time.

Values for week W use only daily data dated on or before W's Friday.
"""
import numpy as np
import pandas as pd


def weekly_cov(raw: dict, syms: list, lookback_days: int, rule: str) -> pd.DataFrame:
    """Annualized trailing daily-return variances/covariances, sampled at each week end."""
    px = pd.DataFrame({s: raw[s]["close"] for s in syms}).dropna()
    r = np.log(px).diff()
    out = {}
    for i, a in enumerate(syms):
        for b in syms[i:]:
            c = r[a].rolling(lookback_days, min_periods=lookback_days).cov(r[b]) * 252
            out[f"cov_{a}_{b}"] = c
    return pd.DataFrame(out).resample(rule).last()


def portfolio_vol(weights: dict, cov_row: pd.Series) -> float:
    syms = list(weights)
    v = 0.0
    for i, a in enumerate(syms):
        for j, b in enumerate(syms):
            key = f"cov_{a}_{b}" if f"cov_{a}_{b}" in cov_row else f"cov_{b}_{a}"
            v += weights[a] * weights[b] * cov_row[key]
    return float(np.sqrt(v)) if v > 0 else 0.0


def vol_scale(weights: dict, cov_row: pd.Series, p: dict) -> float:
    if cov_row.isna().any():
        return 0.0  # no volatility estimate yet -> no position
    if sum(weights.values()) <= 0:
        return 1.0
    pv = portfolio_vol(weights, cov_row)
    if pv <= 0:
        return p["max_scale"]
    return float(min(p["max_scale"], p["vol_target_annual"] / pv))


def weekly_atr(panel: pd.DataFrame, sym: str, n: int) -> pd.Series:
    h, l, c = panel[f"{sym}_high"], panel[f"{sym}_low"], panel[f"{sym}_close"]
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def weekly_cash_rate(raw: dict, series: str, rule: str) -> pd.Series:
    """Weekly simple return of cash from an annual discount-rate series in percent."""
    if series not in raw:
        return pd.Series(dtype=float)
    ann = raw[series]["value"].resample(rule).last().ffill() / 100.0
    return (1 + ann) ** (1 / 52) - 1
