# Backtest report - params v1.3.0
Period 2007-01-12 to 2022-12-30; holdout included: False

## Verdict: FAIL

| Check | Value | Rule | Pass |
|---|---|---|---|
| sharpe | 0.6382 | >= 0.6 | yes |
| max_dd vs SPY | 0.1879 | <= 0.5 of SPY's | yes |
| sensitivity worst sharpe ratio | 0.9468 | >= 0.7 | yes |
| sharpe at 2x costs | 0.5977 | >= 0.5 | yes |
| random-timing percentile | 16.5 | >= 90 | NO |
| MC 95% worst max_dd | -0.2136 | >= -0.25 | yes |

## Headline

| | CAGR | Vol | Sharpe | Max DD | Calmar | Avg exposure | Turnover/yr |
|---|---|---|---|---|---|---|---|
| mes | 5.3% | 6.5% | 0.69 | -9.7% | 0.55 | 41.4% | 6.60 |
| etf | 5.1% | 6.8% | 0.64 | -10.4% | 0.49 | 44.4% | 6.51 |
| spy_buy_hold | 8.5% | 18.6% | 0.49 | -55.2% | 0.15 | 100.0% | n/a |

## Ablations (ETF variant; each removes one component)

| Removed | CAGR | Sharpe | Max DD |
|---|---|---|---|
| (none, full system) | 5.1% | 0.64 | -10.4% |
| no_regime | 4.5% | 0.51 | -13.0% |
| no_pullback | 5.8% | 0.62 | -12.5% |
| no_rotation | 5.2% | 0.67 | -10.4% |
| no_vol_cap | 5.2% | 0.60 | -13.2% |
| no_stops | 5.7% | 0.65 | -11.8% |
| no_kill_switch | 5.1% | 0.64 | -10.4% |
| no_band | 5.1% | 0.64 | -10.6% |

## Blend modes

| Mode | CAGR | Sharpe | Max DD |
|---|---|---|---|
| weighted | 5.1% | 0.64 | -10.4% |
| additive_capped | 6.0% | 0.64 | -13.0% |

## Crisis windows

| Window | Strategy | SPY | Strategy max DD | SPY max DD |
|---|---|---|---|---|
| gfc_2008 | -4.6% | -48.1% | -5.9% | -55.2% |
| euro_2010 | -4.0% | -12.5% | -5.6% | -14.5% |
| us_downgrade_2011 | -0.5% | -9.8% | -1.3% | -15.2% |
| china_oil_2015 | -4.5% | -8.7% | -7.0% | -11.9% |
| q4_2018 | -4.6% | -13.3% | -5.4% | -17.7% |
| covid_2020 | -2.9% | -21.7% | -3.7% | -31.8% |
| bear_2022 | -9.8% | -22.7% | -7.1% | -21.1% |

## Per year

| Year | Strategy | SPY | Strategy DD | SPY DD | Avg exposure |
|---|---|---|---|---|---|
| 2007 | 5.5% | 6.4% | -3.4% | -7.6% | 42.3% |
| 2008 | -0.9% | -39.3% | -2.5% | -42.0% | 5.8% |
| 2009 | 11.5% | 32.4% | -3.3% | -26.6% | 33.1% |
| 2010 | 8.6% | 14.4% | -7.8% | -14.5% | 50.5% |
| 2011 | -4.9% | 2.9% | -10.0% | -17.1% | 35.5% |
| 2012 | 4.0% | 11.7% | -5.5% | -8.7% | 51.4% |
| 2013 | 18.4% | 34.3% | -4.7% | -5.3% | 68.1% |
| 2014 | 5.8% | 15.5% | -3.1% | -6.1% | 57.2% |
| 2015 | -0.9% | 0.4% | -5.4% | -11.9% | 47.3% |
| 2016 | -1.2% | 12.2% | -4.7% | -7.3% | 48.0% |
| 2017 | 15.1% | 21.3% | -2.2% | -2.2% | 68.0% |
| 2018 | 2.0% | -5.1% | -6.3% | -17.7% | 47.4% |
| 2019 | 11.6% | 31.9% | -3.9% | -6.2% | 43.5% |
| 2020 | 4.6% | 17.3% | -8.8% | -31.8% | 36.6% |
| 2021 | 16.7% | 29.8% | -4.1% | -4.0% | 61.3% |
| 2022 | -10.0% | -18.4% | -7.2% | -21.1% | 14.3% |

## Sensitivity (+-20%)

| Param | Value | Sharpe | vs base | Max DD |
|---|---|---|---|---|
| regime.factors.trend.ma_weeks | 32 | 0.64 | 1.01 | -11.6% |
| regime.factors.trend.ma_weeks | 48 | 0.63 | 0.98 | -10.7% |
| regime.factors.vol_structure.calm_below | 0.72 | 0.63 | 0.99 | -9.6% |
| regime.factors.vol_structure.calm_below | 1.08 | 0.66 | 1.03 | -11.7% |
| regime.factors.vol_structure.stress_above | 0.8 | 0.62 | 0.98 | -9.3% |
| regime.factors.vol_structure.stress_above | 1.2 | 0.67 | 1.04 | -10.6% |
| regime.factors.credit.roc_weeks | 10 | 0.68 | 1.07 | -10.4% |
| regime.factors.credit.roc_weeks | 16 | 0.67 | 1.04 | -10.1% |
| regime.factors.credit.bear_below | -0.016 | 0.64 | 1.00 | -10.4% |
| regime.factors.credit.bear_below | -0.024 | 0.64 | 1.00 | -10.4% |
| regime.factors.fin_conditions.chg_weeks | 10 | 0.60 | 0.95 | -12.8% |
| regime.factors.fin_conditions.chg_weeks | 16 | 0.63 | 0.99 | -10.4% |
| regime.factors.breadth.ma_weeks | 21 | 0.61 | 0.96 | -10.4% |
| regime.factors.breadth.ma_weeks | 31 | 0.63 | 0.98 | -12.6% |
| signals.trend.short_weeks | 10 | 0.65 | 1.02 | -10.6% |
| signals.trend.short_weeks | 16 | 0.66 | 1.04 | -10.9% |
| signals.trend.long_weeks | 32 | 0.65 | 1.02 | -9.7% |
| signals.trend.long_weeks | 48 | 0.64 | 1.00 | -10.9% |
| signals.pullback.min_drop | 0.024 | 0.62 | 0.98 | -11.0% |
| signals.pullback.min_drop | 0.036 | 0.64 | 1.00 | -10.2% |
| signals.pullback.max_drop | 0.064 | 0.65 | 1.01 | -10.4% |
| signals.pullback.max_drop | 0.096 | 0.64 | 1.00 | -10.4% |
| rotation.roc_weeks | 10 | 0.61 | 0.96 | -11.3% |
| rotation.roc_weeks | 16 | 0.65 | 1.02 | -10.3% |
| rebalance.band | 0.04 | 0.65 | 1.01 | -10.4% |
| rebalance.band | 0.06 | 0.63 | 0.99 | -10.5% |
| risk.vol_target_annual | 0.096 | 0.65 | 1.03 | -10.0% |
| risk.vol_target_annual | 0.144 | 0.63 | 0.98 | -10.8% |
| risk.stop_atr_mult | 2.0 | 0.72 | 1.13 | -10.1% |
| risk.stop_atr_mult | 3.0 | 0.66 | 1.03 | -11.3% |
| risk.atr_weeks | 11 | 0.67 | 1.04 | -10.4% |
| risk.atr_weeks | 17 | 0.75 | 1.18 | -10.4% |
| risk.kill_switch.max_drawdown | -0.096 | 0.61 | 0.95 | -11.3% |
| risk.kill_switch.max_drawdown | -0.144 | 0.64 | 1.00 | -10.4% |

## Cost stress

- costs x2: CAGR 4.8%, Sharpe 0.60
- costs x3: CAGR 4.5%, Sharpe 0.56

## Random-timing benchmark

200 runs with signal timing scrambled. Strategy Sharpe 0.64; random median 0.72, 90th pct 0.81. Strategy beats 16% of random runs.

## Monte Carlo (block bootstrap of weekly returns)

5000 paths, 8-week blocks. Max DD median -13.0%, 95% worst -21.4%, 99% worst -26.8%. CAGR 5th/50th/95th pct: 2.2% / 5.1% / 8.0%.
