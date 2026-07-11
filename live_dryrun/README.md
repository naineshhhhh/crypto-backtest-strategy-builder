# live_dryrun — macd_custom BTCUSD 5m DRY-RUN signal runner

One self-contained script that logs macd_custom signals for **BTCUSD 5m, all sessions**,
from live public Delta candles. **It never places an order.**

## Run
```
python live_dryrun/run_macd_btcusd_5m.py
```
Runs continuously: warms up on recent candles, then polls every 60s for each newly
closed 5m candle, runs the exact backtest signal logic, and appends any BUY/SELL
signal to `live_dryrun/live_dryrun_signals.jsonl` (also printed to console).

Testing flags: `--backfill N` logs signals for the last N closed candles first;
`--run-seconds S` exits after S seconds. Example smoke test:
```
python live_dryrun/run_macd_btcusd_5m.py --backfill 300 --run-seconds 3
```

## Safety contract
- `DRY_RUN = True` is **hardcoded** at the top of `run_macd_btcusd_5m.py` (not a flag/env var).
- The file imports only read-only helpers (candle fetch, streaming ATR, sizing math).
  `src/data/delta_client.py` has **no order endpoint** — the order-placing client lives in
  `~/crypto-bot`, which this runner never imports or touches. There is no code path here
  that can place a real order.

## What each log row contains
`dry_run: true`, `timestamp`, `symbol`, `timeframe`, `signal` (BUY/SELL), `direction`,
`entry_px` (candle close), `stop` (2×ATR14), `qty` + `notional` (fixed_scaled $1000/$50,
cap 0.25×25×equity — same as the backtest, log-realism only), `atr`, `phase`
(`backfill`/`live`).

## Semantics
Decision on bar **close** (no lookahead); signal = macd/signal-line cross, identical to
`src/strategies/strategy_02_macd_custom.py`. Price series = `MARK:BTCUSD` (the series the
backtest signals on). No session filter — full 24h day.
