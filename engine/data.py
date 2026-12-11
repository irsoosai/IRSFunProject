"""Free-data fetchers and the local data store.

Sources
  Yahoo chart API : SPY QQQ HYG IEF RSP  (daily OHLCV, split/dividend adjusted)
  CBOE CSV        : VIX VIX3M            (official daily history)
  FRED API        : NFCI                 (weekly, needs FRED_API_KEY env var)

Store
  data/latest/<SYMBOL>.csv  overwritten each run; git history keeps every past
  version. data/latest/manifest.json records sha256 + row range per file so a
  run log can prove exactly which data it used.
"""
import hashlib
import io
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from .config import ROOT

STORE = ROOT / "data" / "latest"
UA = {"User-Agent": "Mozilla/5.0 (WeeklyTradingBot; research)"}
COLS = ["open", "high", "low", "close", "volume"]


def _get(url, params=None, tries=3):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=30)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"GET failed after {tries} tries: {url} ({last})")


def fetch_yahoo(symbol: str, start: str) -> pd.DataFrame:
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int(time.time())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    js = _get(url, {"period1": p1, "period2": p2, "interval": "1d",
                    "events": "div,split", "includeAdjustedClose": "true"}).json()
    res = js["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose")
    idx = pd.to_datetime(res["timestamp"], unit="s").normalize()
    df = pd.DataFrame({k: q[k] for k in COLS}, index=idx)
    df = df.dropna(subset=["close"])
    if adj is not None:
        a = pd.Series(adj, index=idx).reindex(df.index)
        f = (a / df["close"]).fillna(1.0)
        for k in ("open", "high", "low", "close"):
            df[k] = df[k] * f
    df.index.name = "date"
    return df[~df.index.duplicated(keep="last")].sort_index()


def fetch_cboe(symbol: str, start: str) -> pd.DataFrame:
    url = f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv"
    raw = pd.read_csv(io.StringIO(_get(url).text))
    raw.columns = [c.strip().lower() for c in raw.columns]
    raw["date"] = pd.to_datetime(raw["date"])
    df = raw.set_index("date")[["open", "high", "low", "close"]].astype(float)
    df["volume"] = 0.0
    return df[df.index >= pd.Timestamp(start)].sort_index()


def fetch_fred(series: str, start: str) -> pd.DataFrame:
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise RuntimeError("FRED_API_KEY not set")
    js = _get("https://api.stlouisfed.org/fred/series/observations",
              {"series_id": series, "api_key": key, "file_type": "json",
               "observation_start": start}).json()
    obs = [(o["date"], o["value"]) for o in js["observations"] if o["value"] != "."]
    df = pd.DataFrame(obs, columns=["date", "value"])
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = df["value"].astype(float)
    return df.set_index("date").sort_index()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh_store(params: dict, store: Path = STORE) -> dict:
    """Fetch everything, write CSVs + manifest. Returns manifest."""
    d = params["data"]
    store.mkdir(parents=True, exist_ok=True)
    jobs = ([(s, fetch_yahoo, "yahoo") for s in d["yahoo_symbols"]]
            + [(s, fetch_cboe, "cboe") for s in d["cboe_symbols"]]
            + [(s, fetch_fred, "fred") for s in d["fred_series"]])
    manifest = {"fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "files": {}, "errors": {}}
    for sym, fn, src in jobs:
        try:
            df = fn(sym, d["start"])
            if df.empty:
                raise RuntimeError("empty result")
            path = store / f"{sym}.csv"
            df.to_csv(path, float_format="%.6f")
            manifest["files"][sym] = {"source": src, "rows": len(df),
                                      "first": str(df.index[0].date()),
                                      "last": str(df.index[-1].date()),
                                      "sha256": _sha(path)}
        except Exception as e:  # noqa: BLE001
            manifest["errors"][sym] = str(e)[:300]
    (store / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def load_store(store: Path = STORE) -> dict[str, pd.DataFrame]:
    out = {}
    for p in sorted(store.glob("*.csv")):
        out[p.stem] = pd.read_csv(p, index_col="date", parse_dates=["date"])
    return out


def store_fingerprint(store: Path = STORE) -> dict:
    """sha256 per file currently in the store (for run logs)."""
    return {p.stem: _sha(p) for p in sorted(store.glob("*.csv"))}
