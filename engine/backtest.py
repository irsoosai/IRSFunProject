"""Layer 4: backtest report.

  python -m engine.backtest                  latest params, development period only
  python -m engine.backtest --params 1.3.0
  python -m engine.backtest --holdout        only allowed if the params file sets
                                             validation.holdout_locked = false

The holdout (validation.holdout_start onward) is removed from the data before
anything runs, so a locked run cannot see it even by accident.

Sections: headline metrics vs SPY buy-and-hold, MES vs ETF, per-year table,
crisis windows, ablations (what each component adds), +-20% parameter
sensitivity, cost stress, random-timing benchmark, block-bootstrap Monte Carlo,
blend-mode comparison, pass/fail checklist.
"""
import argparse
import copy
import json

import numpy as np
import pandas as pd

from .config import ROOT, load_params
from .data import STORE, load_store, store_fingerprint
from .pipeline import build
from .runlog import write_run
from .regime import apply_buckets
from .signals import finalize_targets
from .sim import simulate

OUT = ROOT / "backtest"


# ---------------------------------------------------------------- metrics
def bench_returns(panel, index, sym="SPY"):
    """Buy-and-hold, open-to-open on the same execution weeks as the simulator."""
    o = panel[f"{sym}_open"]
    nxt = o.shift(-1).fillna(panel[f"{sym}_close"])
    return (nxt / o - 1).reindex(index)


def drawdown(ret):
    eq = (1 + ret.fillna(0)).cumprod()
    return eq / eq.cummax() - 1


def metrics(ret, cash, exposure=None, weights=None):
    ret = ret.dropna()
    if len(ret) < 10:
        return {}
    cash = cash.reindex(ret.index).fillna(0.0)
    yrs = len(ret) / 52.0
    eq = (1 + ret).cumprod()
    ex = ret - cash
    sd = ex.std()
    m = {
        "cagr": float(eq.iloc[-1] ** (1 / yrs) - 1),
        "vol": float(ret.std() * np.sqrt(52)),
        "sharpe": float(ex.mean() / sd * np.sqrt(52)) if sd > 0 else 0.0,
        "max_dd": float(drawdown(ret).min()),
        "worst_week": float(ret.min()),
        "best_week": float(ret.max()),
        "years": round(yrs, 1),
    }
    m["calmar"] = m["cagr"] / abs(m["max_dd"]) if m["max_dd"] < 0 else None
    if exposure is not None:
        e = exposure.reindex(ret.index)
        m["avg_exposure"] = float(e.mean())
        m["pct_weeks_invested"] = float((e > 0).mean())
    if weights is not None:
        dw = weights.reindex(ret.index).diff().abs().sum(axis=1)
        m["turnover_per_year"] = float(dw.sum() / yrs)
    return m


def _strat(h, cash):
    syms = [c[2:] for c in h.columns if c.startswith("w_")]
    w = h[[f"w_{s}" for s in syms]]
    return metrics(h["ret"], cash, w.sum(axis=1), w)


# ---------------------------------------------------------------- helpers
def _set(d, path, val):
    keys = path.split(".")
    for k in keys[:-1]:
        d = d[k]
    d[keys[-1]] = val


def _get(d, path):
    for k in path.split("."):
        d = d[k]
    return d


def _etf_only(params):
    p = copy.deepcopy(params)
    p["vehicles"]["variants"] = ["etf"]
    return p


def _run_etf(raw, params, asof):
    res = build(raw, _etf_only(params), asof)
    h = res["sims"]["etf"][0]
    return _strat(h, res["cash"]), h


def _window(ret, a, b):
    r = ret.loc[a:b].dropna()
    if r.empty:
        return None
    return {"return": float((1 + r).prod() - 1), "max_dd": float(drawdown(r).min())}


# ---------------------------------------------------------------- sections
def per_year(h, bench, cash):
    rows = []
    for y, r in h["ret"].groupby(h.index.year):
        b = bench.reindex(r.index)
        w = h.loc[r.index, [c for c in h.columns if c.startswith("w_")]].sum(axis=1)
        rows.append({"year": int(y), "strategy": float((1 + r).prod() - 1),
                     "spy": float((1 + b).prod() - 1),
                     "strategy_max_dd": float(drawdown(r).min()),
                     "spy_max_dd": float(drawdown(b).min()),
                     "avg_exposure": float(w.mean())})
    return rows


def holdout_section(h, bench, cash, hs, params):
    """Metrics for the holdout weeks only, judged by backtest.holdout_criteria."""
    hh = h.loc[h.index >= hs]
    w = hh[[c for c in hh.columns if c.startswith("w_")]]
    strat = metrics(hh["ret"], cash, w.sum(axis=1), w)
    b = bench.reindex(hh.index)
    a = strat["avg_exposure"]
    c = cash.reindex(hh.index).fillna(0.0)
    spy = metrics(b, cash, pd.Series(1.0, index=hh.index))
    matched = metrics(a * b + (1 - a) * c, cash, pd.Series(a, index=hh.index))
    cash_cagr = float((1 + c).prod() ** (52 / len(c)) - 1)
    cr = params["backtest"]["holdout_criteria"]
    checks = [
        {"check": "holdout max_dd", "value": round(strat["max_dd"], 4), "rule": f">= {cr['max_dd_floor']}",
         "pass": strat["max_dd"] >= cr["max_dd_floor"]},
        {"check": "holdout sharpe", "value": round(strat["sharpe"], 4), "rule": f">= {cr['sharpe_min']}",
         "pass": strat["sharpe"] >= cr["sharpe_min"]},
        {"check": "holdout cagr vs cash", "value": round(strat["cagr"] - cash_cagr, 4), "rule": "> 0",
         "pass": strat["cagr"] > cash_cagr},
    ]
    return {"start": str(hh.index[0].date()), "end": str(hh.index[-1].date()),
            "strategy": strat, "spy_buy_hold": spy, "spy_matched_exposure": matched,
            "cash_cagr": cash_cagr, "checklist": checks,
            "verdict": "PASS" if all(x["pass"] for x in checks) else "FAIL",
            "per_year": per_year(hh, b, cash)}


def crisis(h, bench, windows):
    out = {}
    for name, (a, b) in windows.items():
        s, k = _window(h["ret"], a, b), _window(bench, a, b)
        if s and k:
            out[name] = {"strategy": s, "spy": k}
    return out


ABLATIONS = {
    "no_regime": [("regime.exposure_cap.risk_on", 1.0), ("regime.exposure_cap.neutral", 1.0),
                  ("regime.exposure_cap.risk_off", 1.0)],
    "no_pullback": [("signals.blend.mode", "additive_capped"), ("signals.blend.additive_bonus", 0.0)],
    "no_rotation": [("rotation.leader_share", 0.5)],
    "no_vol_cap": [("risk.vol_target_annual", 10.0)],
    "no_stops": [("risk.stop_atr_mult", 1000.0)],
    "no_kill_switch": [("risk.kill_switch.max_drawdown", -1.0)],
    "no_band": [("rebalance.band", 0.0)],
}


def ablations(raw, params, asof):
    out = {}
    for name, changes in ABLATIONS.items():
        p = copy.deepcopy(params)
        for path, v in changes:
            _set(p, path, v)
        out[name] = _run_etf(raw, p, asof)[0]
    return out


def sensitivity(raw, params, asof, base_sharpe):
    bt = params["backtest"]
    pct = bt["sensitivity_pct"]
    rows = []
    for path, kind in bt["sensitivity_params"]:
        base = _get(params, path)
        for sign in (-1, 1):
            v = base * (1 + sign * pct)
            if kind == "int":
                v = int(round(v))
                if v == base:
                    v = base + sign
            p = copy.deepcopy(params)
            _set(p, path, v)
            m = _run_etf(raw, p, asof)[0]
            rows.append({"param": path, "base": base, "value": round(v, 4) if kind == "float" else v,
                         "sharpe": m.get("sharpe"), "cagr": m.get("cagr"), "max_dd": m.get("max_dd"),
                         "sharpe_ratio_to_base": (m.get("sharpe", 0) / base_sharpe
                                                  if base_sharpe else None)})
    return rows


def cost_stress(raw, params, asof):
    out = {}
    for mult in params["backtest"]["cost_multipliers"]:
        p = copy.deepcopy(params)
        for k in p["costs"]:
            p["costs"][k] *= mult
        out[f"x{mult}"] = _run_etf(raw, p, asof)[0]
    return out


def random_timing(res, params, base_sharpe):
    """Scramble the timing of whatever decides exposure, keep everything else.

    target = signals : circularly shift each instrument's signal score (v1.3.0).
    target = regime  : circularly shift the regime score, then re-bucket (v1.4.0+).
    A circular shift keeps how often and how long each state lasts but destroys
    its alignment with the market."""
    bt = params["backtest"]
    n = bt["random_timing_runs"]
    mode = bt.get("random_timing_target", "signals")
    rng = np.random.default_rng(bt["monte_carlo"]["seed"])
    tg, reg = res["tg"], res["reg"]
    syms = params["signals"]["instruments"]
    pe = _etf_only(params)
    valid = tg[[f"score_{s}" for s in syms]].notna().all(axis=1)
    sharpes = []
    if mode == "exposure":
        return _random_exposure(res, pe, base_sharpe, n, rng)
    for _ in range(n):
        t2, r2 = tg.copy(), reg
        if mode == "regime":
            r2 = reg.copy()
            v = r2.loc[valid, "score"].to_numpy()
            r2.loc[valid, "score"] = np.roll(v, rng.integers(26, len(v) - 26))
            r2 = apply_buckets(r2, pe)
        else:
            for s in syms:
                v = t2.loc[valid, f"score_{s}"].to_numpy()
                t2.loc[valid, f"score_{s}"] = np.roll(v, rng.integers(26, len(v) - 26))
        t2 = finalize_targets(t2, r2, pe)
        h = simulate(res["panel"], r2, t2, res["cov"], res["atr"], res["cash"], pe, "etf",
                     daily=res.get("daily"))[0]
        sharpes.append(_strat(h, res["cash"]).get("sharpe", 0.0))
    sh = np.array(sharpes)
    return {"runs": n, "scrambled": mode, "strategy_sharpe": base_sharpe,
            "random_sharpe_p50": float(np.median(sh)), "random_sharpe_p90": float(np.percentile(sh, 90)),
            "percentile_of_strategy": float((sh < base_sharpe).mean() * 100)}


def _random_exposure(res, params, base_sharpe, n, rng):
    """Circularly shift the strategy's realized weights (one offset for all
    instruments), rebuild weekly returns from open-to-open asset returns, cash
    yield and the same per-side costs on the shifted turnover."""
    h = res["sims"]["etf"][0]
    syms = params["signals"]["instruments"]
    W = h[[f"w_{s}" for s in syms]].to_numpy()
    R = np.column_stack([bench_returns(res["panel"], h.index, s).to_numpy() for s in syms])
    c = res["cash"].reindex(h.index).fillna(0.0).to_numpy()
    bps = params["costs"]["etf_bps_per_side"] / 1e4

    def returns(Wx):
        cost = np.abs(np.diff(Wx, axis=0, prepend=Wx[:1] * 0)).sum(axis=1) * bps
        return (Wx * R).sum(axis=1) + (1 - Wx.sum(axis=1)).clip(min=0) * c - cost

    cash_s = pd.Series(c, index=h.index)
    recon = metrics(pd.Series(returns(W), index=h.index), cash_s).get("sharpe", 0.0)
    sh = []
    for _ in range(n):
        k = rng.integers(26, len(W) - 26)
        sh.append(metrics(pd.Series(returns(np.roll(W, k, axis=0)), index=h.index), cash_s).get("sharpe", 0.0))
    sh = np.array(sh)
    return {"runs": n, "scrambled": "exposure", "strategy_sharpe": base_sharpe,
            "strategy_sharpe_reconstructed": float(recon),
            "random_sharpe_p50": float(np.median(sh)), "random_sharpe_p90": float(np.percentile(sh, 90)),
            "percentile_of_strategy": float((sh < base_sharpe).mean() * 100),
            "percentile_reconstructed": float((sh < recon).mean() * 100)}


def monte_carlo(ret, params):
    mc = params["backtest"]["monte_carlo"]
    r = ret.dropna().to_numpy()
    n, b = len(r), mc["block_weeks"]
    rng = np.random.default_rng(mc["seed"])
    dds, cagrs = [], []
    for _ in range(mc["paths"]):
        starts = rng.integers(0, n - b, size=n // b + 1)
        path = np.concatenate([r[s:s + b] for s in starts])[:n]
        eq = np.cumprod(1 + path)
        dds.append((eq / np.maximum.accumulate(eq) - 1).min())
        cagrs.append(eq[-1] ** (52 / n) - 1)
    dds, cagrs = np.array(dds), np.array(cagrs)
    return {"paths": mc["paths"], "block_weeks": b,
            "max_dd_p50": float(np.median(dds)), "max_dd_p95_worst": float(np.percentile(dds, 5)),
            "max_dd_p99_worst": float(np.percentile(dds, 1)),
            "cagr_p5": float(np.percentile(cagrs, 5)), "cagr_p50": float(np.median(cagrs)),
            "cagr_p95": float(np.percentile(cagrs, 95))}


def checklist(rep, params):
    pc = params["backtest"]["pass_criteria"]
    s, b = rep["headline"]["etf"], rep["headline"]["spy_buy_hold"]
    sens = [r["sharpe_ratio_to_base"] for r in rep["sensitivity"] if r["sharpe_ratio_to_base"] is not None]
    items = [
        ("sharpe", s["sharpe"], f">= {pc['sharpe_min']}", s["sharpe"] >= pc["sharpe_min"]),
        ("max_dd vs SPY", s["max_dd"] / b["max_dd"], f"<= {pc['maxdd_ratio_to_spy_max']} of SPY's",
         s["max_dd"] / b["max_dd"] <= pc["maxdd_ratio_to_spy_max"]),
        ("sensitivity worst sharpe ratio", min(sens), f">= {pc['sensitivity_sharpe_floor_ratio']}",
         min(sens) >= pc["sensitivity_sharpe_floor_ratio"]),
        ("sharpe at 2x costs", rep["cost_stress"]["x2"]["sharpe"], f">= {pc['sharpe_at_2x_cost_min']}",
         rep["cost_stress"]["x2"]["sharpe"] >= pc["sharpe_at_2x_cost_min"]),
        ("random-timing percentile", rep["random_timing"]["percentile_of_strategy"],
         f">= {pc['random_timing_percentile_min']}",
         rep["random_timing"]["percentile_of_strategy"] >= pc["random_timing_percentile_min"]),
        ("MC 95% worst max_dd", rep["monte_carlo"]["max_dd_p95_worst"], f">= {pc['mc_p95_maxdd_floor']}",
         rep["monte_carlo"]["max_dd_p95_worst"] >= pc["mc_p95_maxdd_floor"]),
    ]
    return [{"check": c, "value": round(float(v), 4), "rule": r, "pass": bool(ok)} for c, v, r, ok in items]


# ---------------------------------------------------------------- driver
def run_backtest(raw, params, holdout=False, quick=False):
    v = params["validation"]
    if holdout and v.get("holdout_locked", True):
        raise SystemExit("holdout is locked in this params file; create a new version with "
                         "validation.holdout_locked=false and log it in CHANGELOG.md")
    if holdout and "holdout_criteria" not in params.get("backtest", {}):
        raise SystemExit("holdout run needs backtest.holdout_criteria fixed in the params file first")
    hs = pd.Timestamp(v["holdout_start"])
    if holdout:
        asof = max(df.index.max() for df in raw.values())
    else:
        raw = {k: df[df.index < hs] for k, df in raw.items()}
        asof = hs - pd.Timedelta(days=1)
    if quick:
        params = copy.deepcopy(params)
        params["backtest"]["random_timing_runs"] = 10
        params["backtest"]["monte_carlo"]["paths"] = 200
        params["backtest"]["sensitivity_params"] = params["backtest"]["sensitivity_params"][:2]

    res = build(raw, params, asof)
    cash, panel = res["cash"], res["panel"]
    sims = {k: s[0] for k, s in res["sims"].items()}
    h = sims["etf"]
    bench = bench_returns(panel, h.index)
    head = {k: _strat(s, cash) for k, s in sims.items()}
    head["spy_buy_hold"] = metrics(bench, cash, pd.Series(1.0, index=h.index))
    a = head["etf"]["avg_exposure"]
    matched = a * bench + (1 - a) * cash.reindex(h.index).fillna(0.0)
    head["spy_matched_exposure"] = metrics(matched, cash, pd.Series(a, index=h.index))
    base_sh = head["etf"]["sharpe"]

    alt = copy.deepcopy(params)
    alt["signals"]["blend"]["mode"] = ("additive_capped" if params["signals"]["blend"]["mode"] == "weighted"
                                       else "weighted")
    rep = {
        "params_version": params["version"],
        "period": {"start": str(h.index[0].date()), "end": str(h.index[-1].date()),
                   "holdout_included": holdout},
        "headline": head,
        "events": {k: s[1] for k, s in res["sims"].items()},
        "per_year": per_year(h, bench, cash),
        "crisis": crisis(h, bench, params["backtest"]["crisis_windows"]),
        "ablations": ablations(raw, params, asof),
        "blend_modes": ({} if params["signals"].get("mode") == "regime_overlay" else
                        {params["signals"]["blend"]["mode"]: head["etf"],
                         alt["signals"]["blend"]["mode"]: _run_etf(raw, alt, asof)[0]}),
        "sensitivity": sensitivity(raw, params, asof, base_sh),
        "cost_stress": cost_stress(raw, params, asof),
        "random_timing": random_timing(res, params, base_sh),
        "monte_carlo": monte_carlo(h["ret"], params),
    }
    rep["checklist"] = checklist(rep, params)
    rep["verdict"] = "PASS" if all(c["pass"] for c in rep["checklist"]) else "FAIL"
    if holdout:
        rep["holdout"] = holdout_section(h, bench, cash, hs, params)
    curves = pd.DataFrame({f"equity_{k}": s["equity"] for k, s in sims.items()})
    curves["equity_spy_buy_hold"] = params["simulation"]["start_equity_usd"] * (1 + bench).cumprod()
    return rep, curves


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def to_markdown(rep):
    L = [f"# Backtest report - params v{rep['params_version']}",
         f"Period {rep['period']['start']} to {rep['period']['end']}; holdout included: "
         f"{rep['period']['holdout_included']}", ""]
    if "holdout" in rep:
        ho = rep["holdout"]
        L += [f"## HOLDOUT {ho['start']} to {ho['end']}: {ho['verdict']}", "",
              "| Check | Value | Rule | Pass |", "|---|---|---|---|"]
        for c in ho["checklist"]:
            L.append(f"| {c['check']} | {c['value']} | {c['rule']} | {'yes' if c['pass'] else 'NO'} |")
        L += ["", "| Holdout | CAGR | Vol | Sharpe | Max DD | Avg exposure |", "|---|---|---|---|---|---|"]
        for k in ("strategy", "spy_buy_hold", "spy_matched_exposure"):
            m = ho[k]
            L.append(f"| {k} | {_pct(m['cagr'])} | {_pct(m['vol'])} | {m['sharpe']:.2f} | "
                     f"{_pct(m['max_dd'])} | {_pct(m.get('avg_exposure'))} |")
        L += [f"", f"Cash (T-bill) CAGR over holdout: {_pct(ho['cash_cagr'])}", "",
              "| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |", "|---|---|---|---|---|---|"]
        for r in ho["per_year"]:
            L.append(f"| {r['year']} | {_pct(r['strategy'])} | {_pct(r['spy'])} | {_pct(r['strategy_max_dd'])} | "
                     f"{_pct(r['spy_max_dd'])} | {_pct(r['avg_exposure'])} |")
        L += ["", "The sections below cover the FULL period (development + holdout).", ""]
    L += [f"## Verdict (full-period checks): {rep['verdict']}", "",
         "| Check | Value | Rule | Pass |", "|---|---|---|---|"]
    for c in rep["checklist"]:
        L.append(f"| {c['check']} | {c['value']} | {c['rule']} | {'yes' if c['pass'] else 'NO'} |")
    L += ["", "## Headline", "",
          "spy_matched_exposure = SPY at the strategy's average exposure, rest in T-bills (no timing).", "",
          "| | CAGR | Vol | Sharpe | Max DD | Calmar | Avg exposure | Turnover/yr |",
          "|---|---|---|---|---|---|---|---|"]
    for k, m in rep["headline"].items():
        cal = "n/a" if m.get("calmar") is None else f"{m['calmar']:.2f}"
        to = m.get("turnover_per_year")
        L.append(f"| {k} | {_pct(m['cagr'])} | {_pct(m['vol'])} | {m['sharpe']:.2f} | {_pct(m['max_dd'])} | "
                 f"{cal} | {_pct(m.get('avg_exposure'))} | {'n/a' if to is None else f'{to:.2f}'} |")
    L += ["", "## Ablations (ETF variant; each removes one component)", "",
          "| Removed | CAGR | Sharpe | Max DD |", "|---|---|---|---|",
          f"| (none, full system) | {_pct(rep['headline']['etf']['cagr'])} | "
          f"{rep['headline']['etf']['sharpe']:.2f} | {_pct(rep['headline']['etf']['max_dd'])} |"]
    for k, m in rep["ablations"].items():
        L.append(f"| {k} | {_pct(m['cagr'])} | {m['sharpe']:.2f} | {_pct(m['max_dd'])} |")
    if rep["blend_modes"]:
        L += ["", "## Blend modes", "", "| Mode | CAGR | Sharpe | Max DD |", "|---|---|---|---|"]
        for k, m in rep["blend_modes"].items():
            L.append(f"| {k} | {_pct(m['cagr'])} | {m['sharpe']:.2f} | {_pct(m['max_dd'])} |")
    L += ["", "## Crisis windows", "", "| Window | Strategy | SPY | Strategy max DD | SPY max DD |",
          "|---|---|---|---|---|"]
    for k, c in rep["crisis"].items():
        L.append(f"| {k} | {_pct(c['strategy']['return'])} | {_pct(c['spy']['return'])} | "
                 f"{_pct(c['strategy']['max_dd'])} | {_pct(c['spy']['max_dd'])} |")
    L += ["", "## Per year", "", "| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |",
          "|---|---|---|---|---|---|"]
    for r in rep["per_year"]:
        L.append(f"| {r['year']} | {_pct(r['strategy'])} | {_pct(r['spy'])} | {_pct(r['strategy_max_dd'])} | "
                 f"{_pct(r['spy_max_dd'])} | {_pct(r['avg_exposure'])} |")
    L += ["", "## Sensitivity (+-20%)", "", "| Param | Value | Sharpe | vs base | Max DD |", "|---|---|---|---|---|"]
    for r in rep["sensitivity"]:
        L.append(f"| {r['param']} | {r['value']} | {r['sharpe']:.2f} | {r['sharpe_ratio_to_base']:.2f} | "
                 f"{_pct(r['max_dd'])} |")
    L += ["", "## Cost stress", ""]
    for k, m in rep["cost_stress"].items():
        L.append(f"- costs {k}: CAGR {_pct(m['cagr'])}, Sharpe {m['sharpe']:.2f}")
    rt, mc = rep["random_timing"], rep["monte_carlo"]
    L += ["", "## Random-timing benchmark", "",
          f"{rt['runs']} runs with {rt['scrambled']} timing scrambled. Strategy Sharpe {rt['strategy_sharpe']:.2f}; "
          f"random median {rt['random_sharpe_p50']:.2f}, 90th pct {rt['random_sharpe_p90']:.2f}. "
          f"Strategy beats {rt['percentile_of_strategy']:.0f}% of random runs."
          + (f" Reconstructed from weights without stop fills: Sharpe {rt['strategy_sharpe_reconstructed']:.2f}, "
             f"beats {rt['percentile_reconstructed']:.0f}%." if "strategy_sharpe_reconstructed" in rt else ""),
          "", "## Monte Carlo (block bootstrap of weekly returns)", "",
          f"{mc['paths']} paths, {mc['block_weeks']}-week blocks. Max DD median {_pct(mc['max_dd_p50'])}, "
          f"95% worst {_pct(mc['max_dd_p95_worst'])}, 99% worst {_pct(mc['max_dd_p99_worst'])}. "
          f"CAGR 5th/50th/95th pct: {_pct(mc['cagr_p5'])} / {_pct(mc['cagr_p50'])} / {_pct(mc['cagr_p95'])}."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default=None)
    ap.add_argument("--holdout", action="store_true")
    ap.add_argument("--quick", action="store_true", help="small run counts, for testing")
    a = ap.parse_args(argv)
    params = load_params(a.params)
    rep, curves = run_backtest(load_store(), params, a.holdout, a.quick)
    OUT.mkdir(exist_ok=True)
    tag = f"v{params['version']}" + ("_holdout" if a.holdout else "")
    (OUT / f"report_{tag}.json").write_text(json.dumps(rep, indent=2, default=str))
    (OUT / f"report_{tag}.md").write_text(to_markdown(rep))
    curves.to_csv(OUT / f"equity_{tag}.csv", float_format="%.2f")
    (OUT / "latest.json").write_text(json.dumps(
        {"tag": tag, "params_version": params["version"], "holdout": a.holdout,
         "report_json": f"report_{tag}.json", "report_md": f"report_{tag}.md",
         "equity_csv": f"equity_{tag}.csv",
         "holdout_start": params["validation"]["holdout_start"]}, indent=2))
    summary = {"verdict": rep["verdict"], "headline": rep["headline"], "checklist": rep["checklist"]}
    path = write_run("backtest", str(pd.Timestamp.today().date()), params, store_fingerprint(STORE), summary)
    print(to_markdown(rep))
    print("run log:", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
