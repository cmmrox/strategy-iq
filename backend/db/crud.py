"""CRUD operations for StrategyIQ database models."""
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from .models import BacktestRun, SessionCache


# ── BacktestRun ────────────────────────────────────────────────────────────────

def create_backtest_run(db: Session, **kwargs) -> BacktestRun:
    run = BacktestRun(**kwargs)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def get_backtest_run(db: Session, run_id: int) -> Optional[BacktestRun]:
    return db.query(BacktestRun).filter(BacktestRun.id == run_id).first()


def list_backtest_runs(
    db: Session,
    session_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[BacktestRun]:
    q = db.query(BacktestRun)
    if session_id:
        q = q.filter(BacktestRun.session_id == session_id)
    return q.order_by(BacktestRun.created_at.desc()).offset(offset).limit(limit).all()


def delete_backtest_run(db: Session, run_id: int) -> bool:
    run = get_backtest_run(db, run_id)
    if not run:
        return False
    db.delete(run)
    db.commit()
    return True


# ── SessionCache ───────────────────────────────────────────────────────────────

def get_session(db: Session, session_id: str) -> Optional[SessionCache]:
    return db.query(SessionCache).filter(SessionCache.session_id == session_id).first()


def upsert_session(db: Session, session_id: str, **kwargs) -> SessionCache:
    """Create or update a session cache entry."""
    session = get_session(db, session_id)
    if session is None:
        session = SessionCache(session_id=session_id, **kwargs)
        db.add(session)
    else:
        for key, val in kwargs.items():
            setattr(session, key, val)
        session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    return session


def append_chat_message(db: Session, session_id: str, role: str, content: str) -> SessionCache:
    """Add a message to the session's chat history."""
    session = get_session(db, session_id)
    if session is None:
        session = SessionCache(session_id=session_id, chat_history=[])
        db.add(session)
    history = session.chat_history or []
    history.append({"role": role, "content": content})
    session.chat_history = history
    session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    return session
