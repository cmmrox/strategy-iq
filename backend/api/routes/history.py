"""History API routes for past backtest runs."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from db.database import get_db
from db import crud
from utils.logger import logger

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
async def list_history(
    session_id: Optional[str] = Query(default=None, description="Filter by session ID"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """List past backtest runs, optionally filtered by session."""
    runs = crud.list_backtest_runs(db, session_id=session_id, limit=limit, offset=offset)
    return {
        "runs": [
            {
                **run.to_dict(include_results=False),
                "summary_stats": run.summary_stats(),
            }
            for run in runs
        ],
        "total": len(runs),
        "limit": limit,
        "offset": offset,
    }


@router.get("/{run_id}")
async def get_run(run_id: int, db: Session = Depends(get_db)):
    """Get the full results for a specific backtest run."""
    run = crud.get_backtest_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Backtest run {run_id} not found")
    return run.to_dict(include_results=True)


@router.delete("/{run_id}")
async def delete_run(run_id: int, db: Session = Depends(get_db)):
    """Delete a backtest run."""
    deleted = crud.delete_backtest_run(db, run_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Backtest run {run_id} not found")
    logger.info(f"Deleted backtest run {run_id}")
    return {"message": f"Backtest run {run_id} deleted"}
