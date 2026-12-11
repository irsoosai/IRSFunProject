"""Convert weights to tradable units for the two vehicle variants.

  mes : S&P sleeve held as MES contracts, QQQ as ETF shares
  etf : SPY and QQQ as ETF shares (MES-equivalent contracts reported for reference)

One MES contract notional = SPX * $5, with SPX approximated as SPY * 10.
"""
import math


def mes_contract_notional(spy_price: float, vp: dict) -> float:
    return spy_price * vp["spx_per_spy"] * vp["mes_point_value_usd"]


def size_variant(variant: str, weights: dict, prices: dict, capital: float, vp: dict) -> dict:
    """weights: {sym: fraction of capital}; returns units + effective weights."""
    out = {"variant": variant, "positions": {}, "effective_weight": {}}
    for sym, w in weights.items():
        px = prices[sym]
        dollars = max(w, 0.0) * capital
        if variant == "mes" and sym == vp["mes_sleeve"]:
            cn = mes_contract_notional(px, vp)
            n = math.floor(dollars / cn)
            out["positions"]["MES"] = {"contracts": n, "contract_notional": round(cn, 2)}
            out["effective_weight"][sym] = n * cn / capital
        else:
            n = math.floor(dollars / px)
            out["positions"][sym] = {"shares": n, "price": round(px, 4)}
            out["effective_weight"][sym] = n * px / capital
    if variant == "etf" and vp["mes_sleeve"] in weights:
        px = prices[vp["mes_sleeve"]]
        cn = mes_contract_notional(px, vp)
        out["mes_equivalent_contracts"] = round(weights[vp["mes_sleeve"]] * capital / cn, 2)
    out["cash_weight"] = 1 - sum(out["effective_weight"].values())
    return out
