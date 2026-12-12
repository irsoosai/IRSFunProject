# Backtest report - params v1.6.1
Period 2007-01-12 to 2026-12-11; holdout included: True

## HOLDOUT 2023-01-06 to 2026-12-11: PASS

| Check | Value | Rule | Pass |
|---|---|---|---|
| holdout max_dd | -0.0962 | >= -0.25 | yes |
| holdout sharpe | 0.6922 | >= 0.36 | yes |
| holdout cagr vs cash | 0.0628 | > 0 | yes |

| Holdout | CAGR | Vol | Sharpe | Max DD | Avg exposure |
|---|---|---|---|---|---|
| strategy | 10.8% | 9.0% | 0.69 | -9.6% | 59.3% |
| spy_buy_hold | 17.9% | 15.5% | 0.86 | -19.7% | 100.0% |
| spy_matched_exposure | 12.6% | 9.2% | 0.86 | -11.8% | 59.3% |

Cash (T-bill) CAGR over holdout: 4.5%

| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |
|---|---|---|---|---|---|
| 2023 | 21.3% | 24.7% | -7.4% | -9.3% | 58.2% |
| 2024 | 13.2% | 26.1% | -5.5% | -9.0% | 66.4% |
| 2025 | 6.9% | 18.3% | -9.6% | -19.7% | 57.8% |
| 2026 | 2.1% | 3.1% | -6.0% | -9.7% | 54.7% |

The sections below cover the FULL period (development + holdout).

## Verdict (full-period checks): FAIL

| Check | Value | Rule | Pass |
|---|---|---|---|
| sharpe | 0.7042 | >= 0.6 | yes |
| max_dd vs SPY | 0.3148 | <= 0.5 of SPY's | yes |
| sensitivity worst sharpe ratio | 0.8071 | >= 0.7 | yes |
| sharpe at 2x costs | 0.6945 | >= 0.5 | yes |
| random-timing percentile | 92.5 | >= 90 | yes |
| MC 95% worst max_dd | -0.2566 | >= -0.25 | NO |

## Headline

spy_matched_exposure = SPY at the strategy's average exposure, rest in T-bills (no timing).

| | CAGR | Vol | Sharpe | Max DD | Calmar | Avg exposure | Turnover/yr |
|---|---|---|---|---|---|---|---|
| mes | 7.2% | 8.2% | 0.70 | -16.2% | 0.45 | 53.5% | 3.33 |
| etf | 7.8% | 9.0% | 0.70 | -17.4% | 0.45 | 59.7% | 3.26 |
| spy_buy_hold | 10.3% | 18.0% | 0.55 | -55.2% | 0.19 | 100.0% | n/a |
| spy_matched_exposure | 7.1% | 10.7% | 0.55 | -36.4% | 0.20 | 59.7% | n/a |

## Ablations (ETF variant; each removes one component)

| Removed | CAGR | Sharpe | Max DD |
|---|---|---|---|
| (none, full system) | 7.8% | 0.70 | -17.4% |
| no_regime | 7.8% | 0.70 | -17.4% |
| no_pullback | 7.8% | 0.70 | -17.4% |
| no_rotation | 7.8% | 0.70 | -17.4% |
| no_vol_cap | 11.7% | 0.74 | -39.4% |
| no_stops | 7.8% | 0.60 | -21.6% |
| no_kill_switch | 7.8% | 0.70 | -17.4% |
| no_band | 7.7% | 0.70 | -17.3% |

## Crisis windows

| Window | Strategy | SPY | Strategy max DD | SPY max DD |
|---|---|---|---|---|
| gfc_2008 | -15.7% | -48.1% | -17.4% | -55.2% |
| euro_2010 | -5.7% | -12.5% | -7.2% | -14.5% |
| us_downgrade_2011 | -1.0% | -9.8% | -4.4% | -15.2% |
| china_oil_2015 | -4.3% | -8.7% | -8.1% | -11.9% |
| q4_2018 | -5.9% | -13.3% | -7.2% | -17.7% |
| covid_2020 | -0.6% | -21.7% | -5.1% | -31.8% |
| bear_2022 | -8.8% | -22.7% | -7.1% | -21.1% |

## Per year

| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |
|---|---|---|---|---|---|
| 2007 | 3.2% | 6.4% | -5.6% | -7.6% | 66.6% |
| 2008 | -11.8% | -39.3% | -13.1% | -42.0% | 33.3% |
| 2009 | 16.1% | 32.4% | -2.9% | -26.6% | 36.4% |
| 2010 | 8.1% | 14.4% | -7.2% | -14.5% | 52.4% |
| 2011 | 1.0% | 2.9% | -8.2% | -17.1% | 53.1% |
| 2012 | 6.0% | 11.7% | -5.8% | -8.7% | 62.9% |
| 2013 | 23.5% | 34.3% | -4.5% | -5.3% | 80.3% |
| 2014 | 10.1% | 15.5% | -4.3% | -6.1% | 79.3% |
| 2015 | 2.3% | 0.4% | -6.0% | -11.9% | 66.5% |
| 2016 | -0.8% | 12.2% | -5.5% | -7.3% | 65.4% |
| 2017 | 24.4% | 21.3% | -2.6% | -2.2% | 98.1% |
| 2018 | 2.5% | -5.1% | -7.2% | -17.7% | 60.6% |
| 2019 | 15.9% | 31.9% | -5.0% | -6.2% | 57.8% |
| 2020 | 11.9% | 17.3% | -7.8% | -31.8% | 41.9% |
| 2021 | 14.8% | 29.8% | -5.1% | -4.0% | 66.7% |
| 2022 | -7.0% | -18.0% | -7.1% | -21.1% | 34.6% |
| 2023 | 21.3% | 24.7% | -7.4% | -9.3% | 58.2% |
| 2024 | 13.2% | 26.1% | -5.5% | -9.0% | 66.4% |
| 2025 | 6.9% | 18.3% | -9.6% | -19.7% | 57.8% |
| 2026 | 2.1% | 3.1% | -6.0% | -9.7% | 54.7% |

## Sensitivity (+-20%)

| Param | Value | Sharpe | vs base | Max DD |
|---|---|---|---|---|
| rebalance.band | 0.04 | 0.72 | 1.02 | -17.8% |
| rebalance.band | 0.06 | 0.70 | 0.99 | -17.6% |
| risk.vol_target_annual | 0.08 | 0.70 | 1.00 | -13.9% |
| risk.vol_target_annual | 0.12 | 0.71 | 1.00 | -21.5% |
| risk.vol_lookback_days | 50 | 0.70 | 0.99 | -18.0% |
| risk.vol_lookback_days | 76 | 0.69 | 0.98 | -17.8% |
| risk.stop_atr_mult | 2.0 | 0.72 | 1.03 | -14.7% |
| risk.stop_atr_mult | 3.0 | 0.61 | 0.87 | -18.4% |
| risk.atr_weeks | 11 | 0.70 | 0.99 | -16.9% |
| risk.atr_weeks | 17 | 0.73 | 1.04 | -17.5% |
| risk.stop_cooldown_weeks | 1 | 0.70 | 0.99 | -18.1% |
| risk.stop_cooldown_weeks | 3 | 0.57 | 0.81 | -16.2% |
| risk.kill_switch.max_drawdown | -0.16 | 0.69 | 0.98 | -17.5% |
| risk.kill_switch.max_drawdown | -0.24 | 0.70 | 1.00 | -17.4% |
| risk.kill_switch.ma_weeks | 32 | 0.70 | 1.00 | -17.4% |
| risk.kill_switch.ma_weeks | 48 | 0.70 | 1.00 | -17.4% |

## Cost stress

- costs x2: CAGR 7.7%, Sharpe 0.69
- costs x3: CAGR 7.6%, Sharpe 0.68

## Random-timing benchmark

200 runs with exposure timing scrambled. Strategy Sharpe 0.70; random median 0.57, 90th pct 0.69. Strategy beats 92% of random runs. Reconstructed from weights without stop fills: Sharpe 0.60, beats 66%.

## Monte Carlo (block bootstrap of weekly returns)

5000 paths, 8-week blocks. Max DD median -16.5%, 95% worst -25.7%, 99% worst -31.9%. CAGR 5th/50th/95th pct: 4.7% / 7.9% / 11.2%.
