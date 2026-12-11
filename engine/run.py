"""Entry point.

  python -m engine.run                       fetch data, score regime, log run (latest params)
  python -m engine.run --no-fetch            use data already in data/latest
  python -m engine.run --params 1.0.0 --asof 2026-12-11
"""
import argparse
import json

import pandas as pd

from .config import ROOT, load_params
from .data import STORE, load_store, refresh_store, store_fingerprint
from .features import build_weekly_panel, derive
from .regime import compute_regime
from .runlog import write_run

OUT = ROOT / "output"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default=None, help="params version, e.g. 1.0.0 (default latest)")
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

    raw = load_store()
    panel = build_weekly_panel(raw, params, asof)
    feat = derive(panel)
    reg = compute_regime(feat, params)

    OUT.mkdir(exist_ok=True)
    hist = feat.join(reg)
    hist.to_csv(OUT / "regime_history.csv", float_format="%.6f")

    last = reg.iloc[-1]
    latest = {
        "week": str(reg.index[-1].date()),
        "score": int(last["score"]),
        "regime": last["regime"],
        "exposure_cap": float(last["exposure_cap"]),
        "votes": {c[2:]: int(last[c]) for c in reg.columns if c.startswith("v_")},
        "factors_missing": int(last["factors_missing"]),
        "inputs": {k: (None if pd.isna(v) else round(float(v), 6))
                   for k, v in feat.iloc[-1].items()},
    }
    (OUT / "latest.json").write_text(json.dumps(
        {"params_version": params["version"], **latest}, indent=2))
    path = write_run("regime", str(asof.date()), params, store_fingerprint(STORE),
                     {"latest": latest, "fetch_manifest": manifest,
                      "last_13_weeks": reg.tail(13).reset_index().astype(str).to_dict("records")})
    print(json.dumps(latest, indent=2))
    print("run log:", path.relative_to(ROOT))


if __name__ == "__main__":
    main()
