# WeeklyTradingBot

Weekly, rules-based system for SPY, QQQ and MES (MES uses SPY data and signals).
Decisions are made on Friday's close and executed at Monday's open.

## Layers

1. Data + regime (built): five factor votes -> score -> risk_on / neutral / risk_off -> exposure cap
2. Signals (next): trend, pullback entry, QQQ/SPY rotation
3. Portfolio + risk: vol-target sizing, ATR stop, -12% kill switch
4. Backtest: walk-forward, crisis splits, sensitivity, cost stress, random-entry, Monte Carlo
5. Dashboard: index.html (GitHub Pages)

## Regime factors (v1.0.0)

| Factor | Input | +1 | -1 |
|---|---|---|---|
| trend | SPY vs 40-wk MA | above MA, MA rising | below MA, MA falling |
| vol_structure | VIX / VIX3M | < 0.90 | > 1.00 |
| credit | HYG / IEF, 13-wk change | > 0 | < -2% |
| fin_conditions | Chicago Fed NFCI (1-wk publication lag) | < 0 and not rising | > 0 or +0.15 in 13 wks |
| breadth | RSP / SPY vs 26-wk MA | above MA | > 2% below MA |

Score = sum of votes (-5..+5). Score >= 2 is risk_on (cap 100%), <= -2 is risk_off (cap 20%), otherwise neutral (cap 50%).
A factor with missing data votes 0.

## Reproducibility

- `params/params_vX.Y.Z.json` holds every tunable number. Released files are never edited.
- `CHANGELOG.md` records each version: what changed, why, and the backtest before/after.
- `runs/<asof>_v<ver>_<kind>.json` records the full params, the params sha256, the sha256 of every data file, the code commit, and the outputs.
- `data/latest/` is overwritten each run; git history keeps every version.

Reproduce a past run:

```
git checkout <code_commit from run log>
python -m engine.run --no-fetch --params <ver> --asof <asof>
```

## Setup

- Repo secret `FRED_API_KEY` (Settings -> Secrets and variables -> Actions).
- Run manually: Actions -> regime -> Run workflow.

## Local

```
pip install -r requirements.txt
python -m pytest -q tests
FRED_API_KEY=... python -m engine.run
```
