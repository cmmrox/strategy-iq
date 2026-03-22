"""CCXT-based OHLCV data fetcher with pagination and parquet caching."""
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import ccxt
import pandas as pd

from utils.logger import logger

CACHE_DIR = os.getenv("OHLCV_CACHE_DIR", "./data/cache")
EXCHANGE_MAP = {
    "binance": ccxt.binance,
    "bybit": ccxt.bybit,
    "okx": ccxt.okx,
}


def _cache_path(symbol: str, exchange: str, timeframe: str, start: str, end: str) -> Path:
    """Build a deterministic parquet cache path."""
    safe_symbol = symbol.replace("/", "_")
    filename = f"{exchange}_{safe_symbol}_{timeframe}_{start}_{end}.parquet"
    return Path(CACHE_DIR) / filename


def _to_timestamp_ms(date_str: str) -> int:
    """Convert 'YYYY-MM-DD' to millisecond UTC timestamp."""
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def fetch_ohlcv(
    symbol: str,
    timeframe: str,
    start_date: str,
    end_date: str,
    exchange_name: str = "binance",
) -> pd.DataFrame:
    """
    Fetch OHLCV data from exchange with pagination and file-based caching.

    Returns a DataFrame with columns: timestamp, open, high, low, close, volume
    Index is a DatetimeIndex in UTC.
    """
    Path(CACHE_DIR).mkdir(parents=True, exist_ok=True)

    cache_file = _cache_path(symbol, exchange_name, timeframe, start_date, end_date)
    if cache_file.exists():
        logger.debug(f"Loading OHLCV from cache: {cache_file}")
        df = pd.read_parquet(cache_file)
        return df

    logger.info(f"Fetching OHLCV: {symbol} {timeframe} {start_date}→{end_date} from {exchange_name}")

    exchange_cls = EXCHANGE_MAP.get(exchange_name.lower())
    if not exchange_cls:
        raise ValueError(f"Unsupported exchange: {exchange_name}. Choose from: {list(EXCHANGE_MAP)}")

    exchange = exchange_cls({"enableRateLimit": True})

    since_ms = _to_timestamp_ms(start_date)
    end_ms = _to_timestamp_ms(end_date)

    # Normalize symbol for exchange
    # Some exchanges want BTC/USDT, others BTCUSDT
    if "/" not in symbol:
        # Try to auto-insert slash for common quote currencies
        for q in ["USDT", "BTC", "ETH", "BUSD", "USD"]:
            if symbol.endswith(q):
                symbol = f"{symbol[:-len(q)]}/{q}"
                break

    all_candles: list = []
    limit = 1000  # max candles per request for most exchanges

    while since_ms < end_ms:
        try:
            candles = exchange.fetch_ohlcv(symbol, timeframe, since=since_ms, limit=limit)
        except ccxt.BadSymbol:
            # Try without slash
            alt_symbol = symbol.replace("/", "")
            logger.warning(f"Symbol {symbol} not found, trying {alt_symbol}")
            candles = exchange.fetch_ohlcv(alt_symbol, timeframe, since=since_ms, limit=limit)

        if not candles:
            break

        all_candles.extend(candles)

        last_ts = candles[-1][0]
        if last_ts >= end_ms or len(candles) < limit:
            break

        since_ms = last_ts + 1
        time.sleep(exchange.rateLimit / 1000)  # respect rate limit

    if not all_candles:
        raise ValueError(f"No OHLCV data returned for {symbol} {timeframe} {start_date}→{end_date}")

    df = pd.DataFrame(all_candles, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df.set_index("timestamp", inplace=True)
    df.sort_index(inplace=True)

    # Trim to requested date range
    start_dt = pd.Timestamp(start_date, tz="UTC")
    end_dt = pd.Timestamp(end_date, tz="UTC")
    df = df[(df.index >= start_dt) & (df.index <= end_dt)]
    df = df[~df.index.duplicated(keep="first")]

    # Cache to parquet
    df.to_parquet(cache_file)
    logger.info(f"Fetched {len(df)} candles, cached to {cache_file}")

    return df
