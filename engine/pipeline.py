"""One function that turns raw data + params into every layer's output.

Used by the live weekly run, the tests and the backtest, so they can never diverge.
"""
from .features import build_weekly_panel, derive
from .regime import compute_regime
from .risk import weekly_atr, weekly_cash_rate, weekly_cov
from .signals import compute_targets
from .sim import simulate


def build(raw, params, asof):
    panel = build_weekly_panel(raw, params, asof)
    feat = derive(panel)
    reg = compute_regime(feat, params)
    out = {"panel": panel, "feat": feat, "reg": reg}
    if "signals" not in params:
        return out
    out["tg"] = compute_targets(panel, reg, params)
    if "risk" not in params:
        return out
    syms = params["signals"]["instruments"]
    rk, rule = params["risk"], params["data"]["week_ends_on"]
    last = panel.index[-1]
    asof_raw = {k: v[v.index <= last] for k, v in raw.items()}
    out["cov"] = weekly_cov(asof_raw, syms, rk["vol_lookback_days"], rule)
    out["atr"] = {s: weekly_atr(panel, s, rk["atr_weeks"]) for s in syms}
    cash = params.get("cash", {})
    out["cash"] = (weekly_cash_rate(asof_raw, cash["series"], rule)
                   if cash.get("enabled") else weekly_cash_rate({}, "", rule))
    out["daily"] = {s: asof_raw[s] for s in syms}
    out["sims"] = {}
    for v in params["vehicles"]["variants"]:
        out["sims"][v] = simulate(panel, reg, out["tg"], out["cov"], out["atr"],
                                  out["cash"], params, v,
                                  daily=out["daily"])
    return out

