"""Bar-by-bar simulation engine with AI trading agent."""
import math
from typing import Optional, Callable

from backtest.data_fetcher import fetch_ohlcv
from trading_agent.agent import TradingAgent
from trading_agent.news_fetcher import fetch_news
from trading_agent.skill_manager import list_versions
from .sim_portfolio import SimPortfolio
from utils.logger import logger

# Bars per "1 hour" for each timeframe
BARS_PER_HOUR = {
    "1m": 60, "5m": 12, "15m": 4, "30m": 2,
    "1h": 1, "2h": 1, "4h": 1, "6h": 1, "12h": 1, "1d": 1,
}
WARMUP_BARS = 200  # Minimum bars needed before strategy can fire signals


def run_simulation(
    python_code: str,
    symbol: str,
    timeframe: str,
    start_date: str,
    end_date: str,
    initial_capital: float = 10_000.0,
    params: Optional[dict] = None,
    event_callback: Optional[Callable] = None,
    exchange: str = "binance",
) -> dict:
    """
    Run a bar-by-bar agent simulation (synchronous).
    event_callback(event_type: str, data: dict) is called for each event.
    Returns summary dict.
    """
    params = params or {}
    emit = event_callback or (lambda t, d: None)

    # ── Load data ──────────────────────────────────────────────────────────────
    logger.info(f"Simulation: fetching {symbol} {timeframe} {start_date}→{end_date}")
    df = fetch_ohlcv(
        symbol=symbol, timeframe=timeframe,
        start_date=start_date, end_date=end_date,
        exchange_name=exchange,
    )
    logger.info(f"Simulation: loaded {len(df)} bars")

    if len(df) < WARMUP_BARS + 10:
        raise ValueError(f"Not enough data: {len(df)} bars. Need at least {WARMUP_BARS + 10}.")

    # Compile strategy
    exec_globals: dict = {}
    exec(python_code, exec_globals)
    generate_signals = exec_globals.get("generate_signals")
    if not generate_signals:
        raise ValueError("python_code must define generate_signals(df, params)")

    # ── Init ───────────────────────────────────────────────────────────────────
    portfolio = SimPortfolio(initial_capital=initial_capital)
    agent = TradingAgent()
    bars_per_hour = BARS_PER_HOUR.get(timeframe, 1)
    skill_version_start = len(list_versions())

    skipped_signals = 0
    total_signals = 0

    emit("simulation_started", {
        "symbol": symbol,
        "timeframe": timeframe,
        "start_date": start_date,
        "end_date": end_date,
        "total_bars": len(df),
    })

    # ── Main loop ──────────────────────────────────────────────────────────────
    for i in range(WARMUP_BARS, len(df)):
        df_now = df.iloc[:i + 1]
        current_bar = df.iloc[i]
        bar_time = str(current_bar.name)
        bar_date = bar_time[:10]

        # Record equity every bar
        portfolio.record_equity(i, bar_time, float(current_bar["close"]))

        # ── (A) Check SL/TP on open trade ─────────────────────────────────────
        if portfolio.has_open_trade():
            hit = portfolio.check_sl_tp(
                bar_high=float(current_bar["high"]),
                bar_low=float(current_bar["low"]),
                bar_close=float(current_bar["close"]),
                bar_index=i,
                bar_time=bar_time,
            )

            if hit:
                closed = portfolio.closed_trades[-1]
                emit("trade_closed", {
                    "trade": closed.to_dict(),
                    "bar_index": i,
                    "bar_time": bar_time,
                    "stats": portfolio.get_summary_stats(),
                })
                logger.info(f"Trade closed: {hit} | PnL: {closed.pnl_pct:+.2f}%")

                # Trigger outcome analysis
                emit("agent_thinking", {
                    "phase": "outcome_analysis",
                    "bar_index": i,
                    "bar_time": bar_time,
                    "message": "Analyzing trade outcome and updating skills...",
                })
                try:
                    news = fetch_news(bar_date)
                    result = agent.analyze_outcome(
                        closed_trade=closed.to_dict(),
                        df_up_to_now=df_now,
                        news=news,
                        primary_timeframe=timeframe,
                    )
                    emit("agent_thinking_done", {
                        "phase": "outcome_analysis",
                        "tool_calls": _summarize_tool_calls(result.tool_calls),
                    })
                    if result.skill_updated:
                        emit("skill_updated", {
                            "bar_index": i,
                            "bar_time": bar_time,
                            **result.skill_updated,
                        })
                    emit("outcome_analysis", {
                        "summary": result.summary,
                        "bar_index": i,
                        "trade_id": closed.id,
                    })
                except Exception as e:
                    logger.warning(f"Outcome analysis failed: {e}")

        # ── (B) Generate strategy signal (no open trade) ───────────────────────
        if not portfolio.has_open_trade():
            try:
                signal_df = generate_signals(df_now.copy(), params)
                signal = int(signal_df.iloc[-1].get("signal", 0))
                strategy_sl = signal_df.iloc[-1].get("stop_loss")
                strategy_tp = signal_df.iloc[-1].get("take_profit")

                # Convert NaN to None
                if strategy_sl is not None and (isinstance(strategy_sl, float) and math.isnan(strategy_sl)):
                    strategy_sl = None
                if strategy_tp is not None and (isinstance(strategy_tp, float) and math.isnan(strategy_tp)):
                    strategy_tp = None

            except Exception as e:
                logger.warning(f"Strategy signal failed at bar {i}: {e}")
                signal = 0

            if signal != 0:
                total_signals += 1
                emit("signal_generated", {
                    "signal": signal,
                    "direction": "long" if signal == 1 else "short",
                    "bar_index": i,
                    "bar_time": bar_time,
                    "price": float(current_bar["close"]),
                    "strategy_sl": strategy_sl,
                    "strategy_tp": strategy_tp,
                })
                logger.info(f"Signal at bar {i} ({bar_time}): {'LONG' if signal==1 else 'SHORT'}")

                # Trigger agent decision
                emit("agent_thinking", {
                    "phase": "trade_decision",
                    "bar_index": i,
                    "bar_time": bar_time,
                    "message": "Agent analyzing signal...",
                })
                try:
                    decision = agent.decide_trade(
                        signal=signal,
                        current_bar=current_bar,
                        df_up_to_now=df_now,
                        strategy_sl=strategy_sl,
                        strategy_tp=strategy_tp,
                        primary_timeframe=timeframe,
                    )
                    emit("agent_thinking_done", {
                        "phase": "trade_decision",
                        "tool_calls": _summarize_tool_calls(decision.tool_calls),
                    })
                    if decision.skill_updated:
                        emit("skill_updated", {
                            "bar_index": i,
                            "bar_time": bar_time,
                            **decision.skill_updated,
                        })

                    emit("agent_decision", {
                        "action": decision.action,
                        "direction": decision.direction,
                        "reasoning": decision.reasoning,
                        "confidence": decision.confidence,
                        "stop_loss": decision.stop_loss,
                        "take_profit": decision.take_profit,
                        "bar_index": i,
                        "bar_time": bar_time,
                        "price": float(current_bar["close"]),
                    })

                    if decision.action == "place" and decision.stop_loss:
                        trade = portfolio.open_trade(
                            direction=decision.direction,
                            entry_price=float(current_bar["close"]),
                            stop_loss=decision.stop_loss,
                            take_profit=decision.take_profit,
                            reasoning=decision.reasoning,
                            confidence=decision.confidence,
                            bar_index=i,
                            bar_time=bar_time,
                        )
                        emit("trade_opened", {
                            "trade": trade.to_dict(),
                            "bar_index": i,
                            "bar_time": bar_time,
                        })
                        logger.info(f"Trade opened: {decision.direction} @ {current_bar['close']}, SL={decision.stop_loss}")
                    else:
                        skipped_signals += 1

                except Exception as e:
                    logger.error(f"Agent decision failed at bar {i}: {e}")
                    skipped_signals += 1

        # ── (C) Hourly check on open trade ────────────────────────────────────
        elif portfolio.has_open_trade():
            trade = portfolio.current_trade
            bars_since_check = i - trade.last_check_bar
            if bars_since_check >= bars_per_hour:
                trade.last_check_bar = i

                emit("agent_thinking", {
                    "phase": "hourly_check",
                    "bar_index": i,
                    "bar_time": bar_time,
                    "message": "Running hourly trade review...",
                })
                try:
                    result = agent.hourly_check(
                        current_bar=current_bar,
                        df_up_to_now=df_now,
                        open_trade=trade.to_dict(),
                        primary_timeframe=timeframe,
                    )
                    emit("agent_thinking_done", {
                        "phase": "hourly_check",
                        "tool_calls": _summarize_tool_calls(result.tool_calls),
                    })

                    if result.skill_updated:
                        emit("skill_updated", {
                            "bar_index": i,
                            "bar_time": bar_time,
                            **result.skill_updated,
                        })

                    if result.manual_close:
                        closed = portfolio.close_trade(
                            float(current_bar["close"]), "manual_close", i, bar_time
                        )
                        emit("trade_closed", {
                            "trade": closed.to_dict() if closed else {},
                            "bar_index": i,
                            "bar_time": bar_time,
                            "stats": portfolio.get_summary_stats(),
                        })
                        emit("hourly_check", {
                            "adjusted": False,
                            "manual_close": True,
                            "reasoning": result.reasoning,
                            "bar_index": i,
                            "bar_time": bar_time,
                        })
                    elif result.adjusted:
                        portfolio.update_sl_tp(result.new_sl, result.new_tp)
                        emit("sl_tp_adjusted", {
                            "new_sl": result.new_sl,
                            "new_tp": result.new_tp,
                            "reasoning": result.reasoning,
                            "bar_index": i,
                            "bar_time": bar_time,
                        })
                        emit("hourly_check", {
                            "adjusted": True,
                            "manual_close": False,
                            "new_sl": result.new_sl,
                            "new_tp": result.new_tp,
                            "reasoning": result.reasoning,
                            "bar_index": i,
                            "bar_time": bar_time,
                        })
                    else:
                        emit("hourly_check", {
                            "adjusted": False,
                            "manual_close": False,
                            "reasoning": result.reasoning or "No adjustments needed",
                            "bar_index": i,
                            "bar_time": bar_time,
                        })

                except Exception as e:
                    logger.warning(f"Hourly check failed at bar {i}: {e}")

    # ── Close any open trade at end of simulation ─────────────────────────────
    if portfolio.has_open_trade():
        last_bar = df.iloc[-1]
        closed = portfolio.close_trade(
            float(last_bar["close"]), "simulation_end", len(df) - 1, str(last_bar.name)
        )
        if closed:
            emit("trade_closed", {
                "trade": closed.to_dict(),
                "bar_index": len(df) - 1,
                "bar_time": str(last_bar.name),
                "stats": portfolio.get_summary_stats(),
            })

    skill_version_end = len(list_versions())
    summary = portfolio.get_summary_stats()
    summary["total_signals"] = total_signals
    summary["skipped_signals"] = skipped_signals
    summary["signal_acceptance_rate"] = round(
        (total_signals - skipped_signals) / total_signals * 100
        if total_signals > 0 else 0, 2
    )
    summary["skill_version_start"] = skill_version_start
    summary["skill_version_end"] = skill_version_end
    summary["equity_curve"] = portfolio.equity_curve[-1000:]  # cap for response size

    emit("simulation_complete", summary)
    return summary


def _summarize_tool_calls(tool_calls: list) -> list[dict]:
    """Summarize tool calls for UI display (remove large data blobs)."""
    result = []
    for tc in tool_calls:
        result.append({
            "tool": tc.get("tool", ""),
            "summary": _tool_summary(tc),
        })
    return result


def _tool_summary(tc: dict) -> str:
    name = tc.get("tool", "")
    inp = tc.get("input", {})
    res = tc.get("result", {})

    if name == "read_skill_file":
        return "Read skill file"
    elif name == "update_skill_file":
        return f"Updated skill file: {inp.get('reason', '')[:80]}"
    elif name == "get_market_data":
        count = res.get("count", 0) if isinstance(res, dict) else 0
        return f"Fetched {count} {inp.get('timeframe', '')} candles"
    elif name == "get_news":
        count = res.get("count", 0) if isinstance(res, dict) else 0
        return f"Fetched {count} news articles"
    elif name == "place_trade":
        return f"Place {inp.get('direction', '')} @ SL={inp.get('stop_loss', '')} confidence={inp.get('confidence', '')}"
    elif name == "skip_trade":
        return f"Skip: {inp.get('reasoning', '')[:80]}"
    elif name == "adjust_trade":
        return f"Adjust: SL={inp.get('stop_loss', 'unchanged')} TP={inp.get('take_profit', 'unchanged')}"
    elif name == "close_trade":
        return f"Close: {inp.get('reasoning', '')[:80]}"
    elif name == "finish_analysis":
        return f"Analysis done: {inp.get('summary', '')[:80]}"
    return name
