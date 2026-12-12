# Backtest report - params v1.4.0
Period 2007-01-12 to 2022-12-30; holdout included: False

## Verdict: FAIL

| Check | Value | Rule | Pass |
|---|---|---|---|
| sharpe | 0.6958 | >= 0.6 | yes |
| max_dd vs SPY | 0.2329 | <= 0.5 of SPY's | yes |
| sensitivity worst sharpe ratio | 0.9275 | >= 0.7 | yes |
| sharpe at 2x costs | 0.6797 | >= 0.5 | yes |
| random-timing percentile | 57.0 | >= 90 | NO |
| MC 95% worst max_dd | -0.2459 | >= -0.25 | yes |

## Headline

spy_matched_exposure = SPY at the strategy's average exposure, rest in T-bills (no timing).

| | CAGR | Vol | Sharpe | Max DD | Calmar | Avg exposure | Turnover/yr |
|---|---|---|---|---|---|---|---|
| mes | 7.5% | 8.5% | 0.79 | -11.0% | 0.68 | 57.6% | 4.36 |
| etf | 6.8% | 8.8% | 0.70 | -12.9% | 0.53 | 59.5% | 4.21 |
| spy_buy_hold | 8.5% | 18.6% | 0.49 | -55.2% | 0.15 | 100.0% | n/a |
| spy_matched_exposure | 5.8% | 11.0% | 0.49 | -36.4% | 0.16 | 59.5% | n/a |

## Ablations (ETF variant; each removes one component)

| Removed | CAGR | Sharpe | Max DD |
|---|---|---|---|
| (none, full system) | 6.8% | 0.70 | -12.9% |
| no_regime | 8.2% | 0.77 | -12.5% |
| no_pullback | 6.8% | 0.70 | -12.9% |
| no_rotation | 6.8% | 0.70 | -12.9% |
| no_vol_cap | 8.1% | 0.71 | -16.9% |
| no_stops | 7.3% | 0.68 | -14.2% |
| no_kill_switch | 7.6% | 0.76 | -12.4% |
| no_band | 7.2% | 0.73 | -12.9% |

## Crisis windows

| Window | Strategy | SPY | Strategy max DD | SPY max DD |
|---|---|---|---|---|
| gfc_2008 | -10.6% | -48.1% | -12.1% | -55.2% |
| euro_2010 | -7.1% | -12.5% | -8.8% | -14.5% |
| us_downgrade_2011 | 0.5% | -9.8% | -1.7% | -15.2% |
| china_oil_2015 | -3.1% | -8.7% | -6.6% | -11.9% |
| q4_2018 | -5.6% | -13.3% | -6.9% | -17.7% |
| covid_2020 | -2.2% | -21.7% | -5.4% | -31.8% |
| bear_2022 | -10.8% | -22.7% | -8.4% | -21.1% |

## Per year

| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |
|---|---|---|---|---|---|
| 2007 | 4.7% | 6.4% | -5.6% | -7.6% | 58.5% |
| 2008 | -8.0% | -39.3% | -10.0% | -42.0% | 21.3% |
| 2009 | 8.7% | 32.4% | -3.1% | -26.6% | 25.7% |
| 2010 | 9.7% | 14.4% | -8.8% | -14.5% | 62.3% |
| 2011 | -1.0% | 2.9% | -8.2% | -17.1% | 51.5% |
| 2012 | 6.8% | 11.7% | -6.1% | -8.7% | 69.7% |
| 2013 | 27.4% | 34.3% | -5.3% | -5.3% | 92.9% |
| 2014 | 8.5% | 15.5% | -4.0% | -6.1% | 76.8% |
| 2015 | 2.3% | 0.4% | -4.6% | -11.9% | 64.6% |
| 2016 | -0.8% | 12.2% | -5.7% | -7.3% | 67.6% |
| 2017 | 22.7% | 21.3% | -2.5% | -2.2% | 96.1% |
| 2018 | 3.1% | -5.1% | -7.7% | -17.7% | 64.7% |
| 2019 | 17.0% | 31.9% | -5.3% | -6.2% | 59.0% |
| 2020 | 7.9% | 17.3% | -9.4% | -31.8% | 43.8% |
| 2021 | 19.9% | 29.8% | -4.3% | -4.0% | 72.2% |
| 2022 | -12.0% | -18.4% | -8.9% | -21.1% | 25.6% |

## Sensitivity (+-20%)

| Param | Value | Sharpe | vs base | Max DD |
|---|---|---|---|---|
| regime.factors.trend.ma_weeks | 32 | 0.74 | 1.07 | -13.8% |
| regime.factors.trend.ma_weeks | 48 | 0.77 | 1.10 | -12.7% |
| regime.factors.vol_structure.calm_below | 0.72 | 0.70 | 1.00 | -12.9% |
| regime.factors.vol_structure.calm_below | 1.08 | 0.77 | 1.11 | -12.9% |
| regime.factors.vol_structure.stress_above | 0.8 | 0.69 | 0.99 | -12.9% |
| regime.factors.vol_structure.stress_above | 1.2 | 0.71 | 1.02 | -12.9% |
| regime.factors.credit.roc_weeks | 10 | 0.75 | 1.08 | -13.3% |
| regime.factors.credit.roc_weeks | 16 | 0.80 | 1.15 | -11.2% |
| regime.factors.credit.bear_below | -0.016 | 0.71 | 1.01 | -12.9% |
| regime.factors.credit.bear_below | -0.024 | 0.70 | 1.00 | -12.9% |
| regime.factors.fin_conditions.chg_weeks | 10 | 0.65 | 0.93 | -16.7% |
| regime.factors.fin_conditions.chg_weeks | 16 | 0.67 | 0.97 | -12.9% |
| regime.factors.breadth.ma_weeks | 21 | 0.66 | 0.95 | -12.8% |
| regime.factors.breadth.ma_weeks | 31 | 0.67 | 0.96 | -16.4% |
| rebalance.band | 0.04 | 0.70 | 1.01 | -12.9% |
| rebalance.band | 0.06 | 0.71 | 1.02 | -12.9% |
| risk.vol_target_annual | 0.096 | 0.75 | 1.07 | -11.8% |
| risk.vol_target_annual | 0.144 | 0.74 | 1.06 | -13.9% |
| risk.stop_atr_mult | 2.0 | 0.73 | 1.05 | -12.9% |
| risk.stop_atr_mult | 3.0 | 0.65 | 0.93 | -13.8% |
| risk.atr_weeks | 11 | 0.78 | 1.12 | -12.6% |
| risk.atr_weeks | 17 | 0.77 | 1.10 | -13.3% |
| risk.kill_switch.max_drawdown | -0.096 | 0.67 | 0.96 | -18.9% |
| risk.kill_switch.max_drawdown | -0.144 | 0.76 | 1.10 | -12.4% |
| regime.buckets.risk_on_min_score | 1 | 0.75 | 1.08 | -13.7% |
| regime.buckets.risk_on_min_score | 3 | 0.67 | 0.96 | -14.0% |
| regime.buckets.risk_off_max_score | -3 | 0.69 | 0.99 | -14.4% |
| regime.buckets.risk_off_max_score | -1 | 0.67 | 0.96 | -13.0% |
| regime.exposure_cap.neutral | 0.4 | 0.77 | 1.11 | -11.7% |
| regime.exposure_cap.neutral | 0.6 | 0.70 | 1.00 | -13.0% |
| regime.exposure_cap.risk_off | 0.16 | 0.75 | 1.08 | -12.6% |
| regime.exposure_cap.risk_off | 0.24 | 0.71 | 1.02 | -13.1% |

## Cost stress

- costs x2: CAGR 6.6%, Sharpe 0.68
- costs x3: CAGR 6.5%, Sharpe 0.66

## Random-timing benchmark

200 runs with regime timing scrambled. Strategy Sharpe 0.70; random median 0.68, 90th pct 0.78. Strategy beats 57% of random runs.

## Monte Carlo (block bootstrap of weekly returns)

5000 paths, 8-week blocks. Max DD median -15.4%, 95% worst -24.6%, 99% worst -30.8%. CAGR 5th/50th/95th pct: 3.3% / 6.9% / 10.5%.
