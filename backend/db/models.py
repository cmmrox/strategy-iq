"""SQLAlchemy ORM models for StrategyIQ."""
import json
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, JSON
from .database import Base



class BacktestRun(Base):
    """Stores a complete backtest run with all results."""
    __tablename__ = "backtest_runs"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), index=True, nullable=False)
    strategy_name = Column(String(200), default="Unnamed Strategy")
    symbol = Column(String(20), nullable=False)
    exchange = Column(String(20), default="binance")
    timeframes = Column(JSON, nullable=False)      # list of timeframe strings
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    initial_capital = Column(Float, default=10000.0)
    commission = Column(Float, default=0.001)
    slippage = Column(Float, default=0.0005)
    python_code = Column(Text, nullable=True)
    pine_script = Column(Text, nullable=True)
    results = Column(JSON, nullable=True)           # {timeframe: {stats, trades, equity_curve, monthly_pnl}}
    ai_analysis = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self, include_results: bool = True) -> dict:
        d = {
            "id": self.id,
            "session_id": self.session_id,
            "strategy_name": self.strategy_name,
            "symbol": self.symbol,
            "exchange": self.exchange,
            "timeframes": self.timeframes,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "initial_capital": self.initial_capital,
            "commission": self.commission,
            "slippage": self.slippage,
            "ai_analysis": self.ai_analysis,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_results:
            d["results"] = self.results
            d["python_code"] = self.python_code
            d["pine_script"] = self.pine_script
        return d

    def summary_stats(self) -> dict:
        """Return top-level stats from the first timeframe for list views."""
        if not self.results:
            return {}
        first_tf = list(self.results.keys())[0] if self.results else None
        if not first_tf:
            return {}
        stats = self.results[first_tf].get("stats", {})
        return {
            "timeframe": first_tf,
            "total_return_pct": stats.get("total_return_pct", 0),
            "total_trades": stats.get("total_trades", 0),
            "win_rate_pct": stats.get("win_rate_pct", 0),
            "max_drawdown_pct": stats.get("max_drawdown_pct", 0),
            "profit_factor": stats.get("profit_factor", 0),
        }


class SessionCache(Base):
    """Stores per-session AI agent state: strategy code and chat history."""
    __tablename__ = "session_cache"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), unique=True, index=True, nullable=False)
    strategy_name = Column(String(200), default="Unnamed Strategy")
    python_code = Column(Text, nullable=True)
    pine_script = Column(Text, nullable=True)
    strategy_summary = Column(JSON, nullable=True)  # {name, pillars, parameters}
    chat_history = Column(JSON, nullable=True)        # list of {role, content}
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "strategy_name": self.strategy_name,
            "python_code": self.python_code,
            "pine_script": self.pine_script,
            "strategy_summary": self.strategy_summary,
            "chat_history": self.chat_history or [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SimulationRun(Base):
    """Stores an agent simulation run."""
    __tablename__ = "simulation_runs"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), index=True, nullable=False)
    strategy_name = Column(String(200), default="")
    symbol = Column(String(20), nullable=False)
    exchange = Column(String(20), default="binance")
    timeframe = Column(String(10), nullable=False)
    start_date = Column(String(20), nullable=False)
    end_date = Column(String(20), nullable=False)
    initial_capital = Column(Float, default=10000.0)
    params = Column(JSON, nullable=True)
    status = Column(String(20), default="pending")  # pending/running/complete/failed
    total_signals = Column(Integer, default=0)
    skipped_signals = Column(Integer, default=0)
    total_trades = Column(Integer, default=0)
    win_rate_pct = Column(Float, default=0.0)
    total_return_pct = Column(Float, default=0.0)
    skill_version_start = Column(Integer, default=0)
    skill_version_end = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "strategy_name": self.strategy_name,
            "symbol": self.symbol,
            "exchange": self.exchange,
            "timeframe": self.timeframe,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "initial_capital": self.initial_capital,
            "params": self.params,
            "status": self.status,
            "total_signals": self.total_signals,
            "skipped_signals": self.skipped_signals,
            "total_trades": self.total_trades,
            "win_rate_pct": self.win_rate_pct,
            "total_return_pct": self.total_return_pct,
            "skill_version_start": self.skill_version_start,
            "skill_version_end": self.skill_version_end,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class SimulationEvent(Base):
    """Stores individual events from a simulation run."""
    __tablename__ = "simulation_events"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, index=True, nullable=False)
    event_type = Column(String(50), nullable=False)
    bar_index = Column(Integer, nullable=True)
    bar_time = Column(String(50), nullable=True)
    payload = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "run_id": self.run_id,
            "event_type": self.event_type,
            "bar_index": self.bar_index,
            "bar_time": self.bar_time,
            "payload": self.payload,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
