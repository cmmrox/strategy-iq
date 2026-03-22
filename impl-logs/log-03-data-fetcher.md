# Stage 03 — Data Fetcher

**Status:** ✅ Done  
**Date:** 2026-03-21

## What Was Built

- `backtest/data_fetcher.py`: CCXT-based OHLCV fetcher with full pagination and parquet caching
- Supported exchanges: Binance, Bybit, OKX
- Auto-retries with alternating symbol formats (BTC/USDT vs BTCUSDT)
- Paginated fetching: loops `fetch_ohlcv()` until the full date range is covered
- Cache: parquet files in `data/cache/` with deterministic filenames by symbol/exchange/tf/dates

## Decisions

- parquet chosen over CSV for smaller file size and faster I/O
- Cache key includes all parameters (symbol, exchange, tf, start, end) for correctness
- Date trimming after fetch to handle exchange-side rounding
- `check_same_thread=False` for SQLite (needed for FastAPI sync deps)

## Notes

- Cache files are stored at: `{OHLCV_CACHE_DIR}/{exchange}_{symbol}_{tf}_{start}_{end}.parquet`
- If `OHLCV_CACHE_DIR` is not set, defaults to `./data/cache`
- DataFrame index is UTC DatetimeIndex
