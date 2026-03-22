"""Backtest API routes."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from db.database import get_db
from db import crud
from agent.strategy_agent import StrategyAgent
from backtest.engine import run_backtest
from utils.logger import logger

router = APIRouter(prefix="/api/backtest", tags=["backtest"])

VALID_TIMEFRAMES = {"1m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d"}
VALID_EXCHANGES = {"binance", "bybit", "okx"}


class BacktestRequest(BaseModel):
    session_id: str
    symbol: str = Field(default="BTCUSDT", description="e.g. BTCUSDT, ETHUSDT")
    exchange: str = Field(default="binance")
    timeframes: list[str] = Field(default=["1h"])
    start_date: str = Field(description="YYYY-MM-DD")
    end_date: str = Field(description="YYYY-MM-DD")
    initial_capital: float = Field(default=10000.0, gt=0)
    commission: float = Field(default=0.001, ge=0, le=0.1)
    slippage: float = Field(default=0.0005, ge=0, le=0.1)
    params: Optional[dict] = None


class BacktestResponse(BaseModel):
    run_id: int
    session_id: str
    symbol: str
    timeframes: list[str]
    results: dict
    ai_analysis: Optional[str] = None


@router.post("/run", response_model=BacktestResponse)
async def run_backtest_endpoint(request: BacktestRequest, db: Session = Depends(get_db)):
    """Run a backtest for the current session's strategy."""
    # Validation
    invalid_tfs = [tf for tf in request.timeframes if tf not in VALID_TIMEFRAMES]
    if invalid_tfs:
        raise HTTPException(status_code=400, detail=f"Invalid timeframes: {invalid_tfs}")

    if request.exchange.lower() not in VALID_EXCHANGES:
        raise HTTPException(status_code=400, detail=f"Invalid exchange: {request.exchange}. Choose: {list(VALID_EXCHANGES)}")

    if not request.timeframes:
        raise HTTPException(status_code=400, detail="At least one timeframe is required")

    # Get session strategy
    session = crud.get_session(db, request.session_id)
    if not session or not session.python_code:
        raise HTTPException(
            status_code=400,
            detail="No strategy found for this session. Please analyze a Pine Script first."
        )

    strategy_name = session.strategy_name or "Custom Strategy"
    python_code = session.python_code

    logger.info(
        f"Session {request.session_id}: starting backtest "
        f"{request.symbol} {request.timeframes} {request.start_date}→{request.end_date}"
    )

    try:
        agent = StrategyAgent(db=db, session_id=request.session_id)

        results = run_backtest(
            session_id=request.session_id,
            python_code=python_code,
            symbol=request.symbol,
            exchange=request.exchange,
            timeframes=request.timeframes,
            start_date=request.start_date,
            end_date=request.end_date,
            initial_capital=request.initial_capital,
            commission=request.commission,
            slippage=request.slippage,
            params=request.params or {},
            agent=agent,
        )

        # Generate AI analysis
        ai_analysis = None
        successful_results = {k: v for k, v in results.items() if "error" not in v}
        if successful_results:
            try:
                ai_analysis = agent.analyze_results(successful_results)
            except Exception as e:
                logger.warning(f"AI analysis failed: {e}")
                ai_analysis = "AI analysis unavailable."

        # Save to DB
        run = crud.create_backtest_run(
            db,
            session_id=request.session_id,
            strategy_name=strategy_name,
            symbol=request.symbol.upper(),
            exchange=request.exchange.lower(),
            timeframes=request.timeframes,
            start_date=request.start_date,
            end_date=request.end_date,
            initial_capital=request.initial_capital,
            commission=request.commission,
            slippage=request.slippage,
            python_code=python_code,
            pine_script=session.pine_script,
            results=results,
            ai_analysis=ai_analysis,
        )

        return BacktestResponse(
            run_id=run.id,
            session_id=request.session_id,
            symbol=request.symbol.upper(),
            timeframes=request.timeframes,
            results=results,
            ai_analysis=ai_analysis,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Backtest failed for session {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
