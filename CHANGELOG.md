# Parameter change log

One entry per params version. Never edit a released params file; copy it to a
new version, change it, and add an entry here with the reason and the
before/after backtest metrics.

| Version | Date | Changed | Why | Backtest (OOS) before -> after |
|---|---|---|---|---|
| 1.0.0 | 2026-12-11 | Initial: 5-factor regime (trend, VIX term, credit, NFCI, breadth); caps 1.0/0.5/0.2 | Baseline design | n/a (baseline) |
| 1.1.0 | 2026-12-11 | Adds layer 2: trend (13/40-wk) + pullback (3-8% off 4-wk high, risk_on only) signals, blend 0.7/0.3 (mode switchable to additive_capped), QQQ/SPY 13-wk rotation 70/30 with +-1% neutral band, unused share reallocated, 5% rebalance band, vehicle variants mes/etf. Regime identical to 1.0.0 | Layer 2 build | n/a (backtest in layer 4) |
| 1.2.0 | 2026-12-11 | Adds layer 3: portfolio vol cap 12% (63-day cov, cut-only), 2.5x 14-wk ATR stop on weekly lows with 2-wk cooldown, -12% kill switch (resume after 4 wks + risk_on), costs 5 bps ETF / 2 bps MES per side, DTB3 cash yield, MES margin $2,767/contract, weekly open-to-open simulator. MES sleeve trades on whole-contract changes instead of the 5% band. Regime and signals identical to 1.1.0 | Layer 3 build | n/a (backtest in layer 4) |
| 1.3.0 | 2026-12-11 | Trailing ATR stop (ratchets up from highest close since entry, never down); MES contracts sized on account capital (capital_usd) so model and account hold the same contracts; stops listed only for open positions | First real-data run: fixed stop sat 33% below price (1 stop in 19 yrs); model at $347k held 1 MES while $100k account held 0 | n/a (backtest in layer 4) |
| 1.3.0 (cont.) | 2026-12-11 | Added `backtest` section (crisis windows, sensitivity list, cost multipliers, random-timing runs, Monte Carlo, pass criteria). No trading rule changed | Layer 4 build | first report pending |
| 1.4.0 | 2026-12-11 | REDESIGN ROUND 1 of 3. Signal layer off (signals.mode = regime_overlay, score = 1), rotation off (fixed 50/50), so exposure = regime cap x vol cap; risk layer unchanged. Random benchmark scrambles regime timing. Added SPY-at-matched-exposure benchmark. Sensitivity list: dropped unused signal/rotation params, added regime bucket thresholds and caps | v1.3.0 FAIL: beat only 16.5% of random signal-timing runs; ablations showed regime is the edge (no_regime Sharpe 0.64 -> 0.51), rotation/pullback added nothing; avg exposure 44% caused large bull-year lag | v1.3.0 dev: CAGR 5.1%, Sharpe 0.64, max DD -10.4% -> pending |
