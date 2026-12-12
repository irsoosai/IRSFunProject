"""Entry point.

  python -m engine.run                       fetch data, run all layers, log run (latest params)
  python -m engine.run --no-fetch            use data already in data/latest
  python -m engine.run --params 1.2.0 --asof 2026-12-11
"""
import argparse
import json

import pandas as pd

from .config import ROOT, load_params
from .data import STORE, load_store, refresh_store, store_fingerprint
from .pipeline import build
from .runlog import write_run
from .signals import apply_band
from .sizing import size_variant

OUT = ROOT / "output"


def _r(x, n=4):
    return None if x is None or pd.isna(x) else round(float(x), n)


def _regime_latest(feat, reg):
    last = reg.iloc[-1]
    return {
        "week": str(reg.index[-1].date()),
        "score": int(last["score"]),
        "regime": last["regime"],
        "exposure_cap": float(last["exposure_cap"]),
        "votes": {c[2:]: int(last[c]) for c in reg.columns if c.startswith("v_")},
        "factors_missing": int(last["factors_missing"]),
        "inputs": {k: _r(v, 6) for k, v in feat.iloc[-1].items()},
    }


def _signals_latest(tg, syms):
    last = tg.iloc[-1]
    return {s: {"trend": _r(last[f"trend_{s}"]), "pullback": _r(last[f"pullback_{s}"]),
                "score": _r(last[f"score_{s}"]), "share": _r(last[f"share_{s}"]),
                "target_pre_vol": _r(last[f"target_{s}"])} for s in syms}


def _orders(pending, prices, params, variant):
    acct, vp = params["account"], params["vehicles"]
    cap = acct["capital_usd"]
    # round contracts once, on the real account size (not on the model's equity)
    sized = size_variant(variant, pending["weights_unrounded"], prices, cap, vp)
    if variant == "mes":
        n = sized["positions"].get("MES", {}).get("contracts", 0)
        m = n * acct["mes_margin_per_contract_usd"]
        etf_cash = sum(p["shares"] * p["price"] for k, p in sized["positions"].items() if k != "MES")
        sized["mes_margin_usd"] = m
        sized["free_cash_usd"] = round(cap - m - etf_cash, 2)
    sized["stops_for_held"] = pending["stops_now"]
    sized["stop_distance_for_new_entries"] = pending["new_entry_stop_distance"]
    return sized


def _append_history(latest, keep=104):
    """One row per decision week (re-runs of the same week replace it)."""
    path = OUT / "signal_history.json"
    try:
        rows = json.loads(path.read_text())
    except Exception:  # noqa: BLE001
        rows = []
    row = {"week": latest["week"], "params_version": latest["params_version"],
           "regime": latest["regime"], "score": latest["score"], "spy_close": latest["inputs"].get("spy")}
    for v, nw in latest.get("next_week", {}).items():
        o = nw["orders"]
        row[v] = {"weights": {k: round(x, 4) for k, x in o["effective_weight"].items()},
                  "positions": o["positions"], "vol_scale": nw["vol_scale"],
                  "kill_switch_active": nw["kill_switch_active"]}
    rows = [x for x in rows if x.get("week") != row["week"]] + [row]
    rows.sort(key=lambda x: x["week"])
    path.write_text(json.dumps(rows[-keep:], indent=1, default=str))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default=None, help="params version, e.g. 1.2.0 (default latest)")
    ap.add_argument("--asof", default=None, help="YYYY-MM-DD (default today)")
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args(argv)

    params = load_params(a.params)
    asof = pd.Timestamp(a.asof) if a.asof else pd.Timestamp.today().normalize()

    manifest = None
    if not a.no_fetch:
        manifest = refresh_store(params)
        if manifest["errors"]:
            print("fetch errors:", json.dumps(manifest["errors"], indent=2))

    res = build(load_store(), params, asof)
    feat, reg = res["feat"], res["reg"]
    OUT.mkdir(exist_ok=True)
    hist = feat.join(reg)
    latest = {"params_version": params["version"], **_regime_latest(feat, reg)}

    if "tg" in res:
        syms = params["signals"]["instruments"]
        tg = res["tg"]
        hist = hist.join(tg)
        latest["signals"] = _signals_latest(tg, syms)
        latest["qqq_spy_13wk_roc"] = _r(tg["rel_roc"].iloc[-1])
        prices = {s: float(res["panel"][f"{s}_close"].iloc[-1]) for s in syms}
        if "sims" in res:
            latest["next_week"] = {}
            for v, (sh, ev, pend) in res["sims"].items():
                sh.to_csv(OUT / f"sim_{v}.csv", float_format="%.6f")
                latest["next_week"][v] = {
                    "orders": _orders(pend, prices, params, v),
                    "vol_scale": _r(pend["vol_scale"]),
                    "model_equity": _r(pend["equity"], 2),
                    "model_drawdown": _r(pend["equity"] / pend["peak"] - 1),
                    "kill_switch_active": pend["killed"],
                    "review_required": pend["killed"],
                    "cooldown_weeks_left": pend["cooldown_weeks_left"],
                    "recent_events": ev[-5:],
                    "held_now": {k: _r(x) for k, x in pend["held_now"].items()},
                }
        else:
            held = apply_band(tg, syms, params["rebalance"]["band"],
                              params["rebalance"]["always_honor_exits"])
            hist = hist.join(held)
            w = {s: float(held[f"held_{s}"].iloc[-1]) for s in syms}
            latest["variants"] = {v: size_variant(v, w, prices, params["account"]["capital_usd"],
                                                  params["vehicles"])
                                  for v in params["vehicles"]["variants"]}

    hist.to_csv(OUT / "regime_history.csv", float_format="%.6f")
    (OUT / "latest.json").write_text(json.dumps(latest, indent=2, default=str))
    _append_history(latest)
    path = write_run("weekly", str(asof.date()), params, store_fingerprint(STORE),
                     {"latest": latest, "fetch_manifest": manifest})
    print(json.dumps(latest, indent=2, default=str))
    print("run log:", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
