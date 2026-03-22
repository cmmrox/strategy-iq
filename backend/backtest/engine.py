"""VectorBT-based backtest engine with multi-timeframe support."""
import traceback
from typing import Optional

import numpy as np
import pandas as pd

from .data_fetcher import fetch_ohlcv
from .stats import calculate_stats, build_equity_curve, build_monthly_pnl, build_trade_log, build_candle_data
from utils.logger import logger


def _execute_strategy_code(python_code: str, df: pd.DataFrame, params: dict) -> pd.DataFrame:
    """
    Dynamically execute the AI-generated strategy code and return signal df.
    The code must define: generate_signals(df, params) -> pd.DataFrame
    """
    exec_globals: dict = {}
    exec(python_code, exec_globals)  # nosec: code is AI-generated, not user-arbitrary

    generate_signals = exec_globals.get("generate_signals")
    if not generate_signals or not callable(generate_signals):
        raise ValueError("Strategy code must define a function: generate_signals(df, params) -> pd.DataFrame")

    result = generate_signals(df.copy(), params)

    if "signal" not in result.columns:
        raise ValueError("generate_signals() must return a DataFrame with a 'signal' column")

    # Execute at bar close — matches TradingView indicator behaviour.
    # The strategy code already fires signals at the correct bar close,
    # so no additional shift is needed here.
    result["signal"] = result["signal"].fillna(0)

    return result


def _run_single_timeframe(
    df: pd.DataFrame,
    python_code: str,
    params: dict,
    initial_capital: float,
    commission: float,
    slippage: float,
    agent=None,
    max_retries: int = 3,
) -> dict:
    """
    Run a backtest for a single timeframe.
    Returns dict with: stats, equity_curve, monthly_pnl, trades
    """
    import vectorbt as vbt

    signal_df = None
    last_error = None

    for attempt in range(max_retries):
        try:
            signal_df = _execute_strategy_code(python_code, df, params)
            break
        except Exception as e:
            last_error = str(e)
            tb = traceback.format_exc()
            logger.warning(f"Strategy code failed (attempt {attempt + 1}/{max_retries}): {e}")
            if agent and attempt < max_retries - 1:
                logger.info(f"Asking agent to fix code...")
                python_code = agent.fix_code(python_code, f"{e}\n\n{tb}")
            elif attempt == max_retries - 1:
                raise RuntimeError(f"Strategy code failed after {max_retries} attempts: {last_error}")

    if signal_df is None:
        raise RuntimeError("Strategy execution failed")

    entries = signal_df["signal"] == 1
    exits = signal_df["signal"] == -1

    # Build sl_stop and tp_stop series if available
    sl_stop = None
    tp_stop = None
    if "stop_loss" in signal_df.columns:
        sl_vals = signal_df["stop_loss"]
        if not sl_vals.isna().all():
            # Convert to relative stop (fraction of price)
            sl_stop = (signal_df["close"] - sl_vals.fillna(0)) / signal_df["close"]
            sl_stop = sl_stop.clip(lower=0.001, upper=0.99)
            sl_stop = sl_stop.where(entries | exits, other=np.nan)

    if "take_profit" in signal_df.columns:
        tp_vals = signal_df["take_profit"]
        if not tp_vals.isna().all():
            # Convert to relative TP (fraction of price)
            tp_stop = (tp_vals.fillna(0) - signal_df["close"]) / signal_df["close"]
            tp_stop = tp_stop.clip(lower=0.001, upper=10.0)
            tp_stop = tp_stop.where(entries | exits, other=np.nan)

    # Build portfolio
    pf_kwargs = dict(
        close=signal_df["close"],
        entries=entries,
        exits=exits,
        init_cash=initial_capital,
        fees=commission,
        slippage=slippage,
        freq=_infer_freq(signal_df),
    )

    if sl_stop is not None and not sl_stop.isna().all():
        pf_kwargs["sl_stop"] = sl_stop
    if tp_stop is not None and not tp_stop.isna().all():
        pf_kwargs["tp_stop"] = tp_stop

    try:
        pf = vbt.Portfolio.from_signals(**pf_kwargs)
    except Exception as e:
        logger.warning(f"VectorBT with stops failed ({e}), retrying without stops")
        pf_kwargs.pop("sl_stop", None)
        pf_kwargs.pop("tp_stop", None)
        pf = vbt.Portfolio.from_signals(**pf_kwargs)

    stats = calculate_stats(pf, initial_capital)
    equity_curve = build_equity_curve(pf)
    monthly_pnl = build_monthly_pnl(pf, initial_capital)
    trades = build_trade_log(pf)
    candles = build_candle_data(df)

    return {
        "stats": stats,
        "equity_curve": equity_curve,
        "monthly_pnl": monthly_pnl,
        "trades": trades,
        "candles": candles,
    }


def _infer_freq(df: pd.DataFrame) -> str:
    """Infer pandas frequency string from DataFrame index."""
    if len(df) < 2:
        return "1h"
    delta = df.index[1] - df.index[0]
    minutes = int(delta.total_seconds() / 60)
    freq_map = {
        1: "1T", 5: "5T", 15: "15T", 30: "30T",
        60: "1h", 120: "2h", 240: "4h", 360: "6h",
        720: "12h", 1440: "1D",
    }
    return freq_map.get(minutes, f"{minutes}T")


def run_backtest(
    session_id: str,
    python_code: str,
    symbol: str,
    exchange: str,
    timeframes: list[str],
    start_date: str,
    end_date: str,
    initial_capital: float = 10000.0,
    commission: float = 0.001,
    slippage: float = 0.0005,
    params: Optional[dict] = None,
    agent=None,
) -> dict:
    """
    Run backtests for all specified timeframes.

    Returns dict keyed by timeframe string: {timeframe: {stats, equity_curve, monthly_pnl, trades}}
    """
    params = params or {}
    results = {}

    for tf in timeframes:
        logger.info(f"Session {session_id}: running backtest {symbol} {tf} {start_date}→{end_date}")
        try:
            df = fetch_ohlcv(
                symbol=symbol,
                timeframe=tf,
                start_date=start_date,
                end_date=end_date,
                exchange_name=exchange,
            )

            if len(df) < 50:
                logger.warning(f"Not enough candles for {symbol} {tf}: {len(df)} candles")
                results[tf] = {"error": f"Not enough data: only {len(df)} candles available"}
                continue

            tf_result = _run_single_timeframe(
                df=df,
                python_code=python_code,
                params=params,
                initial_capital=initial_capital,
                commission=commission,
                slippage=slippage,
                agent=agent,
            )
            results[tf] = tf_result
            logger.info(
                f"Session {session_id}: {tf} done — "
                f"trades={tf_result['stats']['total_trades']}, "
                f"return={tf_result['stats']['total_return_pct']:.2f}%"
            )

        except Exception as e:
            logger.error(f"Session {session_id}: backtest failed for {tf}: {e}")
            results[tf] = {"error": str(e)}

    return results
