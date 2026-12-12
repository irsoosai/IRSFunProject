"""Layer 2: per-instrument signals, QQQ/SPY rotation, target weights, rebalance band.

Target weights here are BEFORE volatility scaling (layer 3 multiplies them).

  trend_i    = 1.0 / 0.5 / 0.0  (13-wk and 40-wk momentum both / one / neither positive)
  pullback_i = 1.0 if regime == risk_on and price is 3-8% below its 4-wk high and above its 40-wk MA
  score_i    = 0.7 * trend_i + 0.3 * pullback_i            (blend.mode = weighted)
               min(1, trend_i + 0.3 * pullback_i)          (blend.mode = additive_capped)
  share_i    = rotation split (70/30 toward the 13-wk leader, 50/50 inside a +-1% band)
  target_i   = exposure_cap * score_i * share_i / sum(share_j for instruments with score_j > 0)

signals.mode = regime_overlay (v1.4.0+): score_i = 1.0, so target_i = exposure_cap * share_i.
"""
import numpy as np
import pandas as pd


def trend_score(close: pd.Series, p: dict) -> pd.Series:
    s = close / close.shift(p["short_weeks"]) - 1
    l = close / close.shift(p["long_weeks"]) - 1
    n_pos = (s > 0).astype(int) + (l > 0).astype(int)
    out = n_pos.map({2: p["both_positive"], 1: p["one_positive"], 0: p["none_positive"]}).astype(float)
    out[s.isna() | l.isna()] = np.nan
    return out


def pullback_score(close: pd.Series, high: pd.Series, regime: pd.Series, p: dict) -> pd.Series:
    hh = high.rolling(p["high_lookback_weeks"], min_periods=p["high_lookback_weeks"]).max()
    drop = 1 - close / hh
    ma = close.rolling(p["require_above_ma_weeks"], min_periods=p["require_above_ma_weeks"]).mean()
    ok = ((regime == p["only_in_regime"]) & (drop >= p["min_drop"]) & (drop <= p["max_drop"])
          & (close > ma))
    out = ok.astype(float)
    out[hh.isna() | ma.isna()] = np.nan
    return out


def rotation_shares(spy: pd.Series, qqq: pd.Series, p: dict) -> pd.DataFrame:
    rel = qqq / spy
    roc = rel / rel.shift(p["roc_weeks"]) - 1
    q = pd.Series(p["neutral_share"], index=spy.index, dtype=float)
    q[roc > p["band"]] = p["leader_share"]
    q[roc < -p["band"]] = 1 - p["leader_share"]
    return pd.DataFrame({"SPY": 1 - q, "QQQ": q, "rel_roc": roc})


def compute_targets(panel: pd.DataFrame, reg: pd.DataFrame, params: dict) -> pd.DataFrame:
    sp, rp = params["signals"], params["rotation"]
    out = pd.DataFrame(index=reg.index)
    for sym in sp["instruments"]:
        c, h = panel[f"{sym}_close"].reindex(reg.index), panel[f"{sym}_high"].reindex(reg.index)
        out[f"trend_{sym}"] = trend_score(c, sp["trend"])
        out[f"pullback_{sym}"] = pullback_score(c, h, reg["regime"], sp["pullback"])
        b = sp["blend"]
        if sp.get("mode") == "regime_overlay":
            sc = pd.Series(1.0, index=reg.index).where(c.notna())
        elif b.get("mode", "weighted") == "additive_capped":
            sc = (out[f"trend_{sym}"] + b["additive_bonus"] * out[f"pullback_{sym}"]).clip(upper=1.0)
        else:
            sc = b["trend"] * out[f"trend_{sym}"] + b["pullback"] * out[f"pullback_{sym}"]
        out[f"score_{sym}"] = sc
    sh = rotation_shares(panel["SPY_close"].reindex(reg.index),
                         panel["QQQ_close"].reindex(reg.index), rp)
    out["rel_roc"] = sh["rel_roc"]
    for s in sp["instruments"]:
        out[f"share_{s}"] = sh[s]
    return finalize_targets(out, reg, params)


def finalize_targets(out: pd.DataFrame, reg: pd.DataFrame, params: dict) -> pd.DataFrame:
    """score_* and share_* columns -> target_* columns (shared by live run and backtest)."""
    syms, rp = params["signals"]["instruments"], params["rotation"]
    out = out.copy()
    if rp["reallocate_unused_share"]:
        denom = sum(out[f"share_{s}"] * (out[f"score_{s}"] > 0) for s in syms)
        denom = denom.where(denom > 0, 1.0)
    else:
        denom = 1.0
    for s in syms:
        w = reg["exposure_cap"] * out[f"score_{s}"] * out[f"share_{s}"] / denom
        out[f"target_{s}"] = w.fillna(0.0).clip(lower=0.0)
    out["target_total"] = out[[f"target_{s}" for s in syms]].sum(axis=1)
    return out


def apply_band(targets: pd.DataFrame, syms, band: float, honor_exits: bool = True,
               start_held: dict | None = None) -> pd.DataFrame:
    """Hold previous weight unless target moved more than `band`. Full exits always pass."""
    held = dict(start_held or {s: 0.0 for s in syms})
    rows = []
    for _, r in targets.iterrows():
        new = {}
        for s in syms:
            t = float(r[f"target_{s}"])
            if abs(t - held[s]) > band or (honor_exits and t == 0.0 and held[s] > 0):
                new[s] = t
            else:
                new[s] = held[s]
        held = new
        rows.append({f"held_{s}": new[s] for s in syms})
    return pd.DataFrame(rows, index=targets.index)
