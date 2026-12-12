"""Layer 3: weekly simulator. Same code path for the backtest and the live weekly run.

Timing (decision week t, execution bar t+1):
  * Decide on Friday close of week t using only data up to t.
  * Trade at the Monday open of week t+1; hold open(t+1) -> open(t+2).
  * Stop (trailing): set at entry open - k*ATR, then each week raised to
    max(stop, highest close since entry - k*ATR); never lowered.
  * Stop check during bar t+1 (stop_check = daily, v1.6.0+): walk the week's daily
    bars; first day opening at/below the stop fills at that open, otherwise first day
    trading through it fills at the stop; fill reduced by stop_slippage_bps.
    (stop_check = weekly: if the weekly low <= stop, exit at min(open, stop).)
  * After a stop the rest of the period is cash, and the instrument sits out stop_cooldown_weeks.
  * Equity after the period feeds the kill switch, which acts at the next decision.
    Resume: after min_weeks_off when regime is risk_on (resume_rule regime_risk_on)
    or when SPY closes above its ma_weeks average (resume_rule spy_above_ma, v1.5.0+).

Per-decision pipeline:
  layer-2 target -> x portfolio vol scale -> stop cooldown / kill switch -> 5% band
  -> vehicle rounding -> costs. In the mes variant the S&P sleeve skips the 5% band:
  it trades only when the whole-contract count changes.

Weights are fractions of current equity and are re-applied each week (drift ignored).
MES sleeve uses SPY total return: a future returns ~ index total return minus the cash
rate, while the cash not needed for margin earns the cash rate, so the two cancel to
first order. The variants therefore differ by contract rounding, costs and margin.
"""
import math

import numpy as np
import pandas as pd

from .risk import vol_scale


def simulate(panel, reg, tg, cov, atr, cash_rate, params, variant="etf", daily=None):
    syms = params["signals"]["instruments"]
    rk, band = params["risk"], params["rebalance"]["band"]
    ks = rk["kill_switch"]
    vp, acct = params["vehicles"], params["account"]
    bps = params["costs"]["mes_bps_per_side" if variant == "mes" else "etf_bps_per_side"] / 1e4
    etf_bps = params["costs"]["etf_bps_per_side"] / 1e4
    start = pd.Timestamp(params["simulation"]["start"])
    eq = float(params["simulation"]["start_equity_usd"])
    peak = eq
    w = {s: 0.0 for s in syms}
    stop = {s: np.nan for s in syms}
    hc = {s: np.nan for s in syms}  # highest close since entry (trailing stop)
    trailing = rk.get("stop_type", "fixed") == "trailing"
    round_cap = (float(acct["capital_usd"]) if vp.get("mes_round_on") == "account_capital"
                 else None)
    cool = {s: 0 for s in syms}
    killed, killed_at = False, None
    prev_contracts = 0
    idx = tg.index
    rows, events = [], []
    daily_mode = rk.get("stop_check", "weekly") == "daily" and daily is not None
    slip = rk.get("stop_slippage_bps", 0) / 1e4
    days_by_week = {}
    if daily_mode:
        rule = params["data"]["week_ends_on"]
        for s_ in syms:
            d = daily[s_][["open", "low"]].dropna()
            wk = d.index.to_period(rule).end_time.normalize()
            days_by_week[s_] = {k: g.to_numpy() for k, g in d.groupby(wk)}
    if ks.get("resume_rule") == "spy_above_ma":
        _c = panel["SPY_close"].reindex(idx)
        spy_ok = (_c > _c.rolling(ks["ma_weeks"], min_periods=ks["ma_weeks"]).mean())
    else:
        spy_ok = None
    cov = cov.reindex(idx)
    cash_rate = cash_rate.reindex(idx).ffill().fillna(0.0) if len(cash_rate) else pd.Series(0.0, index=idx)

    def decide(t, eq_now, w_now):
        tgt = {s: float(tg[f"target_{s}"].iloc[t]) for s in syms}
        sc = vol_scale(tgt, cov.iloc[t], rk)
        des = {s: tgt[s] * sc for s in syms}
        for s in syms:
            if cool[s] > 0 or killed:
                des[s] = 0.0
        new = {}
        for s in syms:
            if abs(des[s] - w_now[s]) > band or (des[s] == 0.0 and w_now[s] > 0):
                new[s] = des[s]
            else:
                new[s] = w_now[s]
        contracts = None
        if variant == "mes":
            ms = vp["mes_sleeve"]
            new[ms] = des[ms]  # whole contracts are the band for MES (1 contract ~ 35% of $100k)
        unrounded = dict(new)
        if variant == "mes":
            notional = float(panel[f"{ms}_close"].iloc[t]) * vp["spx_per_spy"] * vp["mes_point_value_usd"]
            base = round_cap or eq_now
            contracts = math.floor(new[ms] * base / notional) if notional > 0 else 0
            new[ms] = contracts * notional / base
        return tgt, sc, des, new, contracts, unrounded

    for t in range(len(idx) - 1):
        if idx[t] < start:
            continue
        b = idx[t + 1]
        tgt, sc, des, new, contracts, _ = decide(t, eq, w)
        for s in syms:
            if cool[s] > 0:
                cool[s] -= 1

        turnover = {s: abs(new[s] - w[s]) for s in syms}
        if variant == "mes":
            ms = vp["mes_sleeve"]
            if contracts == prev_contracts:
                turnover[ms] = 0.0
            prev_contracts = contracts
        cost = sum(turnover[s] * (bps if (variant == "mes" and s == vp["mes_sleeve"]) else etf_bps)
                   for s in syms)

        port_r = 0.0
        stopped = []
        for s in syms:
            o1 = float(panel[f"{s}_open"].loc[b])
            a_t = float(atr[s].iloc[t])
            if new[s] > 0 and w[s] == 0:
                stop[s] = o1 - rk["stop_atr_mult"] * a_t
                hc[s] = o1
            elif new[s] > 0 and trailing and not np.isnan(hc[s]):
                stop[s] = max(stop[s], hc[s] - rk["stop_atr_mult"] * a_t)
            if new[s] == 0:
                stop[s] = np.nan
                hc[s] = np.nan
                continue
            lo = float(panel[f"{s}_low"].loc[b])
            nxt = (float(panel[f"{s}_open"].iloc[t + 2]) if t + 2 < len(idx)
                   else float(panel[f"{s}_close"].loc[b]))
            hit, px = False, None
            if not np.isnan(stop[s]):
                if daily_mode and b in days_by_week[s]:
                    for d_open, d_low in days_by_week[s][b]:
                        if d_open <= stop[s]:
                            hit, px = True, d_open
                            break
                        if d_low <= stop[s]:
                            hit, px = True, stop[s]
                            break
                elif lo <= stop[s]:
                    hit, px = True, min(o1, stop[s])
            if hit:
                px = px * (1 - slip)
                port_r += new[s] * (px / o1 - 1)
                stopped.append(s)
                events.append({"week": str(b.date()), "event": "stop", "symbol": s,
                               "stop": round(float(stop[s]), 2), "fill": round(float(px), 2)})
            else:
                port_r += new[s] * (nxt / o1 - 1)
                hc[s] = max(hc[s], float(panel[f"{s}_close"].loc[b]))
        cash_w = max(0.0, 1.0 - sum(new.values()))
        rc = float(cash_rate.iloc[t])
        eq_prev = eq
        eq = eq * (1 + port_r + cash_w * rc - cost)
        held_during = dict(new)
        for s in stopped:
            new[s] = 0.0
            stop[s] = np.nan
            hc[s] = np.nan
            cool[s] = rk["stop_cooldown_weeks"]
            if variant == "mes" and s == vp["mes_sleeve"]:
                prev_contracts = 0
        w = new
        peak = max(peak, eq)
        dd = eq / peak - 1

        if not killed and dd <= ks["max_drawdown"]:
            killed, killed_at = True, t + 1
            events.append({"week": str(b.date()), "event": "kill_switch", "drawdown": round(dd, 4)})
        elif killed and (t + 1 - killed_at) >= ks["min_weeks_off"] and (
                bool(spy_ok.iloc[t + 1]) if spy_ok is not None
                else reg["regime"].iloc[t + 1] == "risk_on"):
            killed, peak = False, eq
            events.append({"week": str(b.date()), "event": "resume"})

        rows.append({"week": b, "decision_week": idx[t], "equity": eq,
                     "ret": eq / eq_prev - 1, "drawdown": eq / peak - 1,
                     "vol_scale": sc, "cash_w": cash_w, "cost": cost, "killed": killed,
                     "regime": reg["regime"].iloc[t],
                     **{f"target_{s}": tgt[s] for s in syms},
                     **{f"w_{s}": held_during[s] for s in syms},
                     "stopped": ",".join(stopped),
                     **({"mes_contracts": contracts} if variant == "mes" else {})})

    hist = pd.DataFrame(rows).set_index("week") if rows else pd.DataFrame()

    def _next_stop(s, t):
        if trailing and not np.isnan(hc[s]):
            return max(stop[s], hc[s] - rk["stop_atr_mult"] * float(atr[s].iloc[t]))
        return stop[s]

    t = len(idx) - 1
    tgt, sc, des, nxt_w, contracts, unrounded = decide(t, eq, w)
    pending = {"decision_week": str(idx[t].date()), "vol_scale": sc, "killed": killed,
               "target": tgt, "desired": des, "weights": nxt_w, "weights_unrounded": unrounded,
               "mes_contracts": contracts,
               "held_now": dict(w),
               "stops_now": {s: round(_next_stop(s, t), 2) for s in syms
                             if w[s] > 0 and not np.isnan(stop[s])},
               "new_entry_stop_distance": {s: round(rk["stop_atr_mult"] * float(atr[s].iloc[t]), 2)
                                           for s in syms},
               "cooldown_weeks_left": dict(cool), "equity": eq, "peak": peak}
    return hist, events, pending
