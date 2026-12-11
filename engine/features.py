"""Daily data -> point-in-time weekly panel.

Rules that prevent lookahead:
  * Weekly bar for week W uses only daily bars dated inside W (label = Friday).
  * A week is used only if its Friday label <= asof (no partial weeks).
  * Macro series are shifted by their publication lag (NFCI: released the
    following Wednesday -> usable one week later).
  * Forward-fill of gaps is capped at max_ffill_weeks.
"""
import pandas as pd


def weekly_ohlc(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    g = df.resample(rule)
    w = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(),
                      "low": g["low"].min(), "close": g["close"].last()})
    return w.dropna(subset=["close"])


def build_weekly_panel(raw: dict[str, pd.DataFrame], params: dict,
                       asof: str | pd.Timestamp | None = None) -> pd.DataFrame:
    d = params["data"]
    rule = d["week_ends_on"]
    asof = pd.Timestamp(asof) if asof is not None else pd.Timestamp.today().normalize()
    cols = {}
    for sym in d["yahoo_symbols"] + d["cboe_symbols"]:
        if sym not in raw:
            continue
        w = weekly_ohlc(raw[sym][raw[sym].index <= asof], rule)
        cols[f"{sym}_close"] = w["close"]
        if sym in params["account"]["instruments"] or sym == params["account"]["mes_proxy"]:
            cols[f"{sym}_open"] = w["open"]
            cols[f"{sym}_high"] = w["high"]
            cols[f"{sym}_low"] = w["low"]
    for s in d["fred_series"]:
        if s not in raw:
            continue
        ser = raw[s]["value"]
        ser = ser.resample(rule).last()
        lag = d["publication_lag_weeks"].get(s, 0)
        # shift the dates forward (not the values) so the newest release is
        # kept and lands on the week it actually becomes usable
        cols[s] = ser.shift(lag, freq=rule) if lag else ser
    panel = pd.DataFrame(cols).sort_index()
    panel = panel[panel.index <= asof]
    panel = panel.ffill(limit=d["max_ffill_weeks"])
    panel.index.name = "week"
    return panel


def derive(panel: pd.DataFrame) -> pd.DataFrame:
    """Ratios used by the regime factors."""
    out = pd.DataFrame(index=panel.index)

    def ratio(a, b):
        if a in panel and b in panel:
            return panel[a] / panel[b]
        return pd.Series(float("nan"), index=panel.index)

    out["vix_term"] = ratio("VIX_close", "VIX3M_close")
    out["credit"] = ratio("HYG_close", "IEF_close")
    out["breadth"] = ratio("RSP_close", "SPY_close")
    out["spy"] = panel.get("SPY_close")
    out["nfci"] = panel.get("NFCI")
    return out
