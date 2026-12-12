# Backtest report - params v1.5.0
Period 2007-01-12 to 2022-12-30; holdout included: False

## Verdict: FAIL

| Check | Value | Rule | Pass |
|---|---|---|---|
| sharpe | 0.7234 | >= 0.6 | yes |
| max_dd vs SPY | 0.3992 | <= 0.5 of SPY's | yes |
| sensitivity worst sharpe ratio | 0.8422 | >= 0.7 | yes |
| sharpe at 2x costs | 0.7141 | >= 0.5 | yes |
| random-timing percentile | 97.5 | >= 90 | yes |
| MC 95% worst max_dd | -0.2883 | >= -0.25 | NO |

## Headline

spy_matched_exposure = SPY at the strategy's average exposure, rest in T-bills (no timing).

| | CAGR | Vol | Sharpe | Max DD | Calmar | Avg exposure | Turnover/yr |
|---|---|---|---|---|---|---|---|
| mes | 8.0% | 9.7% | 0.75 | -19.9% | 0.40 | 64.1% | 3.81 |
| etf | 8.0% | 10.2% | 0.72 | -22.0% | 0.36 | 67.2% | 3.61 |
| spy_buy_hold | 8.5% | 18.6% | 0.49 | -55.2% | 0.15 | 100.0% | n/a |
| spy_matched_exposure | 6.4% | 12.5% | 0.49 | -40.3% | 0.16 | 67.2% | n/a |

## Ablations (ETF variant; each removes one component)

| Removed | CAGR | Sharpe | Max DD |
|---|---|---|---|
| (none, full system) | 8.0% | 0.72 | -22.0% |
| no_regime | 8.0% | 0.72 | -22.0% |
| no_pullback | 8.0% | 0.72 | -22.0% |
| no_rotation | 8.0% | 0.72 | -22.0% |
| no_vol_cap | 10.5% | 0.72 | -38.9% |
| no_stops | 7.4% | 0.57 | -22.4% |
| no_kill_switch | 8.5% | 0.76 | -21.0% |
| no_band | 7.8% | 0.71 | -21.9% |

## Crisis windows

| Window | Strategy | SPY | Strategy max DD | SPY max DD |
|---|---|---|---|---|
| gfc_2008 | -18.7% | -48.1% | -20.6% | -55.2% |
| euro_2010 | -6.4% | -12.5% | -8.1% | -14.5% |
| us_downgrade_2011 | -1.5% | -9.8% | -5.3% | -15.2% |
| china_oil_2015 | -4.2% | -8.7% | -8.5% | -11.9% |
| q4_2018 | -7.2% | -13.3% | -8.6% | -17.7% |
| covid_2020 | -0.2% | -21.7% | -5.3% | -31.8% |
| bear_2022 | -10.3% | -22.7% | -8.5% | -21.1% |

## Per year

| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |
|---|---|---|---|---|---|
| 2007 | 3.6% | 6.4% | -6.5% | -7.6% | 74.9% |
| 2008 | -15.8% | -39.3% | -15.7% | -42.0% | 38.0% |
| 2009 | 14.9% | 32.4% | -3.1% | -26.6% | 34.0% |
| 2010 | 11.2% | 14.4% | -8.1% | -14.5% | 63.0% |
| 2011 | 2.2% | 2.9% | -8.0% | -17.1% | 61.3% |
| 2012 | 8.1% | 11.7% | -6.2% | -8.7% | 73.9% |
| 2013 | 27.4% | 34.3% | -5.3% | -5.3% | 92.9% |
| 2014 | 13.0% | 15.5% | -4.1% | -6.1% | 88.3% |
| 2015 | 3.5% | 0.4% | -6.4% | -11.9% | 77.3% |
| 2016 | 0.2% | 12.2% | -5.7% | -7.3% | 74.1% |
| 2017 | 23.8% | 21.3% | -2.4% | -2.2% | 96.4% |
| 2018 | 1.5% | -5.1% | -8.6% | -17.7% | 67.9% |
| 2019 | 19.2% | 31.9% | -5.8% | -6.2% | 67.4% |
| 2020 | 14.7% | 17.3% | -8.9% | -31.8% | 47.2% |
| 2021 | 18.9% | 29.8% | -5.0% | -4.0% | 77.3% |
| 2022 | -8.7% | -18.4% | -8.5% | -21.1% | 40.9% |

## Sensitivity (+-20%)

| Param | Value | Sharpe | vs base | Max DD |
|---|---|---|---|---|
| rebalance.band | 0.04 | 0.71 | 0.98 | -21.8% |
| rebalance.band | 0.06 | 0.72 | 1.00 | -21.6% |
| risk.vol_target_annual | 0.096 | 0.73 | 1.00 | -16.3% |
| risk.vol_target_annual | 0.144 | 0.75 | 1.03 | -23.8% |
| risk.vol_lookback_days | 50 | 0.72 | 1.00 | -21.8% |
| risk.vol_lookback_days | 76 | 0.70 | 0.97 | -21.4% |
| risk.stop_atr_mult | 2.0 | 0.82 | 1.13 | -17.7% |
| risk.stop_atr_mult | 3.0 | 0.61 | 0.84 | -21.6% |
| risk.atr_weeks | 11 | 0.77 | 1.06 | -20.0% |
| risk.atr_weeks | 17 | 0.80 | 1.11 | -21.5% |
| risk.stop_cooldown_weeks | 1 | 0.70 | 0.96 | -22.0% |
| risk.stop_cooldown_weeks | 3 | 0.63 | 0.87 | -19.4% |
| risk.kill_switch.max_drawdown | -0.16 | 0.76 | 1.05 | -17.8% |
| risk.kill_switch.max_drawdown | -0.24 | 0.76 | 1.05 | -21.0% |
| risk.kill_switch.ma_weeks | 32 | 0.74 | 1.02 | -21.2% |
| risk.kill_switch.ma_weeks | 48 | 0.73 | 1.00 | -22.1% |

## Cost stress

- costs x2: CAGR 7.9%, Sharpe 0.71
- costs x3: CAGR 7.8%, Sharpe 0.70

## Random-timing benchmark

200 runs with exposure timing scrambled. Strategy Sharpe 0.72; random median 0.49, 90th pct 0.65. Strategy beats 98% of random runs. Reconstructed from weights without stop fills: Sharpe 0.60, beats 80%.

## Monte Carlo (block bootstrap of weekly returns)

5000 paths, 8-week blocks. Max DD median -17.8%, 95% worst -28.8%, 99% worst -35.3%. CAGR 5th/50th/95th pct: 3.9% / 8.1% / 12.2%.
