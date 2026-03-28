"""Virtual portfolio for the agent simulation."""
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, Any
from datetime import datetime, timezone


@dataclass
class OpenTrade:
    id: str
    direction: str
    entry_price: float
    entry_bar_index: int
    entry_time: str
    stop_loss: float
    take_profit: Optional[float]
    size: float
    reasoning: str
    confidence: int
    last_check_bar: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ClosedTrade:
    id: str
    direction: str
    entry_price: float
    entry_bar_index: int
    entry_time: str
    stop_loss: float
    take_profit: Optional[float]
    size: float
    reasoning: str
    confidence: int
    exit_price: float
    exit_time: str
    exit_bar_index: int
    exit_reason: str
    pnl_usdt: float
    pnl_pct: float
    duration_bars: int

    def to_dict(self) -> dict:
        return asdict(self)


class SimPortfolio:
    """Virtual portfolio tracker for agent simulation."""

    def __init__(self, initial_capital: float = 10_000.0, risk_pct: float = 0.01):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.risk_pct = risk_pct  # fraction of capital to risk per trade
        self.current_trade: Optional[OpenTrade] = None
        self.closed_trades: list[ClosedTrade] = []
        self.equity_curve: list[dict] = []

    def has_open_trade(self) -> bool:
        return self.current_trade is not None

    def open_trade(
        self,
        direction: str,
        entry_price: float,
        stop_loss: float,
        take_profit: Optional[float],
        reasoning: str,
        confidence: int,
        bar_index: int,
        bar_time: str,
    ) -> OpenTrade:
        if self.current_trade:
            raise RuntimeError("Already have an open trade")

        # Position sizing: risk N% of capital on SL distance
        sl_distance = abs(entry_price - stop_loss)
        if sl_distance <= 0:
            sl_distance = entry_price * 0.01  # fallback 1%

        risk_amount = self.capital * self.risk_pct
        size = risk_amount / sl_distance  # units of base asset

        self.current_trade = OpenTrade(
            id=str(uuid.uuid4())[:8],
            direction=direction,
            entry_price=entry_price,
            entry_bar_index=bar_index,
            entry_time=bar_time,
            stop_loss=stop_loss,
            take_profit=take_profit,
            size=size,
            reasoning=reasoning,
            confidence=confidence,
            last_check_bar=bar_index,
        )
        return self.current_trade

    def update_sl_tp(
        self,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
    ) -> None:
        if not self.current_trade:
            return
        if stop_loss is not None:
            self.current_trade.stop_loss = stop_loss
        if take_profit is not None:
            self.current_trade.take_profit = take_profit

    def check_sl_tp(
        self, bar_high: float, bar_low: float, bar_close: float, bar_index: int, bar_time: str
    ) -> Optional[str]:
        """
        Check if current bar hits SL or TP.
        Returns: "stop_loss" | "take_profit" | None
        Also closes the trade internally if hit.
        """
        if not self.current_trade:
            return None

        t = self.current_trade
        hit = None
        exit_price = bar_close

        if t.direction == "long":
            if bar_low <= t.stop_loss:
                hit = "stop_loss"
                exit_price = t.stop_loss
            elif t.take_profit and bar_high >= t.take_profit:
                hit = "take_profit"
                exit_price = t.take_profit
        else:  # short
            if bar_high >= t.stop_loss:
                hit = "stop_loss"
                exit_price = t.stop_loss
            elif t.take_profit and bar_low <= t.take_profit:
                hit = "take_profit"
                exit_price = t.take_profit

        if hit:
            self._close_trade_internal(exit_price, hit, bar_index, bar_time)

        return hit

    def close_trade(
        self, exit_price: float, reason: str, bar_index: int, bar_time: str
    ) -> Optional[ClosedTrade]:
        if not self.current_trade:
            return None
        return self._close_trade_internal(exit_price, reason, bar_index, bar_time)

    def _close_trade_internal(
        self, exit_price: float, reason: str, bar_index: int, bar_time: str
    ) -> ClosedTrade:
        t = self.current_trade
        if t.direction == "long":
            pnl_usdt = (exit_price - t.entry_price) * t.size
        else:
            pnl_usdt = (t.entry_price - exit_price) * t.size

        pnl_pct = (pnl_usdt / self.capital) * 100
        self.capital += pnl_usdt

        closed = ClosedTrade(
            id=t.id,
            direction=t.direction,
            entry_price=t.entry_price,
            entry_bar_index=t.entry_bar_index,
            entry_time=t.entry_time,
            stop_loss=t.stop_loss,
            take_profit=t.take_profit,
            size=t.size,
            reasoning=t.reasoning,
            confidence=t.confidence,
            exit_price=exit_price,
            exit_time=bar_time,
            exit_bar_index=bar_index,
            exit_reason=reason,
            pnl_usdt=round(pnl_usdt, 2),
            pnl_pct=round(pnl_pct, 4),
            duration_bars=bar_index - t.entry_bar_index,
        )
        self.closed_trades.append(closed)
        self.current_trade = None
        return closed

    def record_equity(self, bar_index: int, bar_time: str, current_price: Optional[float] = None) -> None:
        """Record current equity (including unrealized P&L if trade open)."""
        equity = self.capital
        if self.current_trade and current_price:
            t = self.current_trade
            if t.direction == "long":
                unrealized = (current_price - t.entry_price) * t.size
            else:
                unrealized = (t.entry_price - current_price) * t.size
            equity = self.capital + unrealized

        self.equity_curve.append({
            "bar_index": bar_index,
            "time": bar_time,
            "equity": round(equity, 2),
            "has_open_trade": bool(self.current_trade),
        })

    def get_summary_stats(self) -> dict:
        trades = self.closed_trades
        if not trades:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate_pct": 0.0,
                "total_return_pct": 0.0,
                "total_pnl_usdt": 0.0,
                "profit_factor": 0.0,
                "avg_confidence": 0.0,
                "skipped_signals": 0,
            }

        wins = [t for t in trades if t.pnl_usdt > 0]
        losses = [t for t in trades if t.pnl_usdt <= 0]
        gross_profit = sum(t.pnl_usdt for t in wins)
        gross_loss = abs(sum(t.pnl_usdt for t in losses))

        return {
            "total_trades": len(trades),
            "winning_trades": len(wins),
            "losing_trades": len(losses),
            "win_rate_pct": round(len(wins) / len(trades) * 100, 2),
            "total_return_pct": round((self.capital - self.initial_capital) / self.initial_capital * 100, 4),
            "total_pnl_usdt": round(self.capital - self.initial_capital, 2),
            "profit_factor": round(gross_profit / gross_loss, 4) if gross_loss > 0 else 0.0,
            "avg_confidence": round(sum(t.confidence for t in trades) / len(trades), 1),
        }
