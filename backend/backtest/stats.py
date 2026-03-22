"""Comprehensive backtest statistics calculator."""
import math
from typing import Any
import numpy as np
import pandas as pd


def safe_float(value: Any, default: float = 0.0) -> float:
    """Convert a value to float, returning default if NaN/None/inf."""
    try:
        v = float(value)
        return default if (math.isnan(v) or math.isinf(v)) else v
    except (TypeError, ValueError):
        return default


def calculate_stats(pf, initial_capital: float) -> dict:
    """
    Extract comprehensive statistics from a VectorBT Portfolio object.
    Returns a flat dict of all relevant metrics.
    """
    try:
        raw_stats = pf.stats()
    except Exception:
        raw_stats = {}

    trades = pf.trades.records_readable if len(pf.trades.records) > 0 else pd.DataFrame()

    # P&L
    final_value = safe_float(pf.final_value().iloc[0] if hasattr(pf.final_value(), 'iloc') else pf.final_value())
    total_pnl = final_value - initial_capital
    total_return_pct = (total_pnl / initial_capital) * 100

    # Trade stats
    if len(trades) > 0:
        pnl_col = "PnL" if "PnL" in trades.columns else "pnl"
        pnls = trades[pnl_col].values if pnl_col in trades.columns else np.array([])

        winning = pnls[pnls > 0]
        losing = pnls[pnls < 0]

        total_trades = len(pnls)
        winning_trades = len(winning)
        losing_trades = len(losing)
        win_rate_pct = (winning_trades / total_trades * 100) if total_trades > 0 else 0

        gross_profit = float(winning.sum()) if len(winning) > 0 else 0.0
        gross_loss = abs(float(losing.sum())) if len(losing) > 0 else 0.0
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)

        avg_win = float(winning.mean()) if len(winning) > 0 else 0.0
        avg_loss = float(losing.mean()) if len(losing) > 0 else 0.0
        best_trade = float(pnls.max()) if len(pnls) > 0 else 0.0
        worst_trade = float(pnls.min()) if len(pnls) > 0 else 0.0

        # Expectancy = (win_rate * avg_win) + (loss_rate * avg_loss)
        win_rate = winning_trades / total_trades if total_trades > 0 else 0
        loss_rate = 1 - win_rate
        expectancy = (win_rate * avg_win) + (loss_rate * avg_loss)
    else:
        total_trades = winning_trades = losing_trades = 0
        win_rate_pct = profit_factor = avg_win = avg_loss = 0.0
        best_trade = worst_trade = expectancy = 0.0

    # Max drawdown
    try:
        max_dd = safe_float(pf.max_drawdown().iloc[0] if hasattr(pf.max_drawdown(), 'iloc') else pf.max_drawdown())
        max_dd_pct = max_dd * 100
    except Exception:
        max_dd_pct = 0.0

    # Sharpe ratio
    try:
        sharpe = safe_float(pf.sharpe_ratio().iloc[0] if hasattr(pf.sharpe_ratio(), 'iloc') else pf.sharpe_ratio())
    except Exception:
        sharpe = 0.0

    return {
        "total_return_pct": safe_float(total_return_pct),
        "total_pnl_usdt": safe_float(total_pnl),
        "final_value_usdt": safe_float(final_value),
        "initial_capital": safe_float(initial_capital),
        "total_trades": int(total_trades),
        "winning_trades": int(winning_trades),
        "losing_trades": int(losing_trades),
        "win_rate_pct": safe_float(win_rate_pct),
        "profit_factor": safe_float(profit_factor, default=0.0),
        "max_drawdown_pct": safe_float(max_dd_pct),
        "sharpe_ratio": safe_float(sharpe),
        "avg_win_usdt": safe_float(avg_win),
        "avg_loss_usdt": safe_float(avg_loss),
        "expectancy_usdt": safe_float(expectancy),
        "best_trade_usdt": safe_float(best_trade),
        "worst_trade_usdt": safe_float(worst_trade),
    }


def build_equity_curve(pf) -> list[dict]:
    """Build equity curve as list of {timestamp, value} dicts."""
    try:
        equity = pf.value()
        if hasattr(equity, 'iloc'):
            equity = equity.iloc[:, 0] if equity.ndim > 1 else equity
        return [
            {
                "timestamp": str(idx),
                "value": safe_float(val),
            }
            for idx, val in equity.items()
        ]
    except Exception:
        return []


def build_monthly_pnl(pf, initial_capital: float) -> list[dict]:
    """Build monthly P&L bar chart data."""
    try:
        equity = pf.value()
        if hasattr(equity, 'iloc'):
            equity = equity.iloc[:, 0] if equity.ndim > 1 else equity
        
        # Resample to month-end
        monthly = equity.resample("ME").last()
        monthly_returns = monthly.pct_change().fillna(0)
        monthly_pnl_usdt = monthly.diff().fillna(monthly.iloc[0] - initial_capital)

        return [
            {
                "month": str(idx)[:7],  # YYYY-MM
                "pnl_usdt": safe_float(pnl),
                "pnl_pct": safe_float(ret * 100),
            }
            for idx, pnl, ret in zip(monthly_pnl_usdt.index, monthly_pnl_usdt.values, monthly_returns.values)
        ]
    except Exception:
        return []


def build_candle_data(df: "pd.DataFrame") -> list[dict]:
    """Build OHLCV candle data for frontend charting (max 10 000 candles)."""
    try:
        # Limit to last 10 000 candles to keep response size sane
        df_slice = df.iloc[-10000:] if len(df) > 10000 else df
        result = []
        for idx, row in df_slice.iterrows():
            ts = idx
            if hasattr(ts, "timestamp"):
                time_val = int(ts.timestamp())
            else:
                time_val = int(pd.Timestamp(ts).timestamp())
            result.append({
                "time": time_val,
                "open": safe_float(row["open"]),
                "high": safe_float(row["high"]),
                "low": safe_float(row["low"]),
                "close": safe_float(row["close"]),
                "volume": safe_float(row.get("volume", 0)),
            })
        return result
    except Exception:
        return []


def build_trade_log(pf) -> list[dict]:
    """Build human-readable trade log."""
    if len(pf.trades.records) == 0:
        return []

    try:
        trades = pf.trades.records_readable
    except Exception:
        return []

    result = []
    for _, row in trades.iterrows():
        try:
            entry_time = str(row.get("Entry Timestamp", row.get("entry_time", "")))
            exit_time = str(row.get("Exit Timestamp", row.get("exit_time", "")))
            entry_price = safe_float(row.get("Avg Entry Price", row.get("entry_price", 0)))
            exit_price = safe_float(row.get("Avg Exit Price", row.get("exit_price", 0)))
            pnl = safe_float(row.get("PnL", row.get("pnl", 0)))
            size = safe_float(row.get("Size", row.get("size", 0)))
            ret = safe_float(row.get("Return", row.get("return", 0)))

            pnl_pct = ret * 100
            direction = "Long" if size > 0 else "Short"
            exit_reason = str(row.get("Exit Type", "Signal"))

            result.append({
                "entry_time": entry_time,
                "exit_time": exit_time,
                "direction": direction,
                "entry_price": entry_price,
                "exit_price": exit_price,
                "stop_loss": None,
                "take_profit": None,
                "pnl_usdt": pnl,
                "pnl_pct": pnl_pct,
                "exit_reason": exit_reason,
            })
        except Exception:
            continue

    return result
