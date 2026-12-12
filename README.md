# WeeklyTradingBot

Weekly, rules-based system for SPY, QQQ and MES (MES uses SPY data and signals).
Decisions are made on Friday's close and executed at Monday's open.

## Layers

1. Data + regime (built): five factor votes -> score -> risk_on / neutral / risk_off -> exposure cap
2. Signals (built): trend, pullback entry, QQQ/SPY rotation, rebalance band, MES vs ETF variants
3. Portfolio + risk (built): vol cap, ATR stop + cooldown, -12% kill switch, costs, cash yield, MES margin
4. Backtest (built): headline vs SPY, per-year, crisis windows, ablations, +-20% sensitivity, cost stress, random-timing, Monte Carlo, pass/fail
5. Dashboard (built): index.html on GitHub Pages; weekly run scheduled Fridays 23:30 UTC (5:30 pm CST)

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

## Current design (v1.6.0): risk overlay

Design history: v1.3.0 (signals) and v1.4.0 (regime overlay) both failed the random-timing check; ablations showed the
vol cap and trailing stops carried the edge. v1.5.0 holds a 100% target, 50/50 SPY/QQQ, and lets the 12% vol cap and the
trailing ATR stops cut exposure. The regime score is still computed and shown, but does not change exposure.
Kill switch: -20% catastrophe backstop, resumes after >= 4 weeks once SPY closes above its 40-week average.
v1.6.0 (final round 3 of 3): stops checked on daily bars with gap fills and 5 bps slippage; vol target 10%.
No further changes on the development data. Next step: one holdout run from a separate params version.

## Signals (v1.1.0 - v1.3.0)

| Step | Rule |
|---|---|
| trend | 1.0 if 13-wk and 40-wk momentum both > 0, 0.5 if one, 0 if neither |
| pullback | 1.0 if regime is risk_on, price 3-8% below its 4-wk high, and above its 40-wk MA |
| score | weighted: 0.7*trend + 0.3*pullback, or additive_capped: min(1, trend + 0.3*pullback) |
| rotation | QQQ/SPY 13-wk change > +1%: 70/30 to QQQ; < -1%: 30/70 to SPY; else 50/50 |
| target | exposure_cap * score * share, with unused share moved to the instrument still in trend |
| band | hold last week's weight unless the target moves > 5%; full exits always execute |

Vehicle variants, both reported every week:
- mes: S&P sleeve as MES contracts (SPX ~ SPY*10, $5/pt, rounded down), QQQ as ETF shares
- etf: SPY and QQQ as ETF shares, MES-equivalent contracts shown for reference

Weights are before volatility scaling (layer 3).

## Risk and simulation (v1.2.0)

| Item | Rule |
|---|---|
| timing | decide Friday close; trade Monday open; hold open to next open |
| vol cap | scale = min(1, target / portfolio vol from 63-day covariance); target 12% (v1.2-1.5), 10% (v1.6); only ever cuts |
| stop | trailing: entry open - 2.5 x 14-wk ATR, raised weekly to highest close since entry - 2.5 x ATR, never lowered; checked on daily bars (v1.6: gap fills at day open, else stop, minus 5 bps; earlier: weekly low, fill at min(open, stop)); 2-wk cooldown |
| kill switch | equity -12% from peak: go flat; resume after >= 4 wks when regime is risk_on (live: REVIEW REQUIRED flag) |
| costs | 5 bps per side ETF, 2 bps MES |
| cash | uninvested cash earns the 3-month T-bill rate (FRED DTB3) |
| MES | contracts = floor(weight x account capital / notional); trades only when the count changes; margin $2,767/contract reported |

Outputs: `output/latest.json` (next week's orders per variant, stops, margin, model equity, kill status),
`output/sim_etf.csv` and `output/sim_mes.csv` (full weekly simulation history).

## Backtest (layer 4)

Run: Actions -> backtest -> Run workflow. Report lands in `backtest/report_v<ver>.md` (also shown on the run's summary page),
with full detail in `report_v<ver>.json` and equity curves in `equity_v<ver>.csv`.

- Development period only: data from `validation.holdout_start` (2023-01-01) onward is deleted before the run.
- The holdout can only be run from a params version with `holdout_locked: false`, which must be logged in CHANGELOG.md.
- Random-timing check (v1.5.0+): the strategy's own weekly exposure series is circularly shifted 200 times; the real timing must beat 90% of shifts.
- Pass criteria (all must pass): Sharpe >= 0.6; max DD <= half of SPY's; every +-20% parameter change keeps >= 70% of base Sharpe;
  Sharpe >= 0.5 at 2x costs; beats >= 90% of random-timing runs; Monte Carlo 95% worst max DD >= -25%.
- Ablations remove one component at a time (regime, pullback, rotation, vol cap, stops, kill switch, band) to show what each adds.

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

- GitHub Pages: Settings -> Pages -> Deploy from a branch -> main, / (root). Dashboard: https://irsoosai.github.io/WeeklyTradingBot/

- Repo secret `FRED_API_KEY` (Settings -> Secrets and variables -> Actions).
- Run manually: Actions -> regime -> Run workflow.

## Local

```
pip install -r requirements.txt
python -m pytest -q tests
FRED_API_KEY=... python -m engine.run
```
