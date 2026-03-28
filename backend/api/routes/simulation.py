"""Simulation API routes — REST + SSE."""
import asyncio
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from db.database import get_db, SessionLocal
from db import crud
from db.models import SimulationRun, SimulationEvent
from trading_agent.skill_manager import read_skill, list_versions, get_version, get_diff
from simulation.sim_engine import run_simulation
from utils.logger import logger

router = APIRouter(prefix="/api/simulation", tags=["simulation"])

# In-memory event queues keyed by run_id
_event_queues: dict[int, asyncio.Queue] = {}


class SimRunRequest(BaseModel):
    session_id: str
    symbol: str = Field(default="BTCUSDT")
    exchange: str = Field(default="binance")
    timeframe: str = Field(default="1h")
    start_date: str
    end_date: str
    initial_capital: float = Field(default=10000.0, gt=0)
    params: Optional[dict] = None


@router.post("/run")
async def start_simulation(
    request: SimRunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Start an agent simulation. Returns run_id immediately; simulation runs in background."""
    session = crud.get_session(db, request.session_id)
    if not session or not session.python_code:
        raise HTTPException(status_code=400, detail="No strategy found. Analyze a Pine Script first.")

    run = SimulationRun(
        session_id=request.session_id,
        strategy_name=session.strategy_name or "Custom Strategy",
        symbol=request.symbol.upper(),
        exchange=request.exchange.lower(),
        timeframe=request.timeframe,
        start_date=request.start_date,
        end_date=request.end_date,
        initial_capital=request.initial_capital,
        params=request.params,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    run_id = run.id
    _event_queues[run_id] = asyncio.Queue()

    python_code = session.python_code
    loop = asyncio.get_event_loop()

    background_tasks.add_task(
        _run_simulation_bg,
        run_id=run_id,
        python_code=python_code,
        request=request,
        loop=loop,
    )

    return {"run_id": run_id, "status": "started"}


@router.get("/{run_id}/status")
async def get_run_status(run_id: int, db: Session = Depends(get_db)):
    run = db.query(SimulationRun).filter(SimulationRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run.to_dict()


@router.get("/{run_id}/events/stream")
async def stream_events(run_id: int, request: Request, db: Session = Depends(get_db)):
    """SSE stream of simulation events."""
    async def event_generator():
        queue = _event_queues.get(run_id)

        # If run already complete, stream from DB
        run = db.query(SimulationRun).filter(SimulationRun.id == run_id).first()
        if run and run.status in ("complete", "failed"):
            events = db.query(SimulationEvent).filter(
                SimulationEvent.run_id == run_id
            ).order_by(SimulationEvent.id).all()
            for ev in events:
                data = json.dumps(ev.to_dict())
                yield f"data: {data}\n\n"
            yield 'data: {"event_type": "stream_end"}\n\n'
            return

        if not queue:
            yield 'data: {"event_type": "error", "payload": {"message": "Run not found or not started"}}\n\n'
            return

        while True:
            if await request.is_disconnected():
                break
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                if event is None:  # sentinel
                    yield 'data: {"event_type": "stream_end"}\n\n'
                    break
                yield f"data: {json.dumps(event)}\n\n"
            except asyncio.TimeoutError:
                yield 'data: {"event_type": "heartbeat"}\n\n'

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{run_id}/events")
async def get_all_events(
    run_id: int,
    limit: int = 500,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """Get all events for a completed run."""
    events = (
        db.query(SimulationEvent)
        .filter(SimulationEvent.run_id == run_id)
        .order_by(SimulationEvent.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    total = db.query(SimulationEvent).filter(SimulationEvent.run_id == run_id).count()
    return {
        "run_id": run_id,
        "events": [e.to_dict() for e in events],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/skill/current")
async def get_current_skill():
    """Get current SKILL.md content."""
    return {"content": read_skill(), "versions": len(list_versions())}


@router.get("/skill/versions")
async def get_skill_versions():
    """List all skill versions."""
    return {"versions": list_versions()}


@router.get("/skill/diff/{v1}/{v2}")
async def get_skill_diff(v1: int, v2: int):
    """Get diff between two skill versions."""
    try:
        diff = get_diff(v1, v2)
        return {"diff": diff, "v1": v1, "v2": v2}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/skill/version/{n}")
async def get_skill_version(n: int):
    """Get a specific skill version."""
    try:
        content = get_version(n)
        return {"content": content, "version": n}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/runs")
async def list_runs(
    session_id: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List simulation runs."""
    q = db.query(SimulationRun)
    if session_id:
        q = q.filter(SimulationRun.session_id == session_id)
    total = q.count()
    runs = q.order_by(SimulationRun.id.desc()).offset(offset).limit(limit).all()
    return {"runs": [r.to_dict() for r in runs], "total": total}


@router.delete("/{run_id}")
async def delete_run(run_id: int, db: Session = Depends(get_db)):
    """Delete a simulation run and its events."""
    db.query(SimulationEvent).filter(SimulationEvent.run_id == run_id).delete()
    db.query(SimulationRun).filter(SimulationRun.id == run_id).delete()
    db.commit()
    return {"message": "Deleted", "run_id": run_id}


async def _run_simulation_bg(
    run_id: int,
    python_code: str,
    request: SimRunRequest,
    loop: asyncio.AbstractEventLoop,
):
    """Background task that runs the simulation and pushes events to the SSE queue."""
    db = SessionLocal()
    queue = _event_queues.get(run_id)

    def emit(event_type: str, data: dict):
        """Store event in DB and push to SSE queue (thread-safe)."""
        try:
            ev = SimulationEvent(
                run_id=run_id,
                event_type=event_type,
                bar_index=data.get("bar_index"),
                bar_time=data.get("bar_time") or data.get("time"),
                payload=data,
            )
            db.add(ev)
            db.commit()
        except Exception as e:
            logger.warning(f"Failed to save event: {e}")

        if queue:
            event_dict = {"event_type": event_type, "payload": data}
            try:
                asyncio.run_coroutine_threadsafe(
                    queue.put(event_dict),
                    loop,
                ).result(timeout=1.0)
            except Exception as e:
                logger.warning(f"Failed to push event to queue: {e}")

    try:
        # Update status to running
        run = db.query(SimulationRun).filter(SimulationRun.id == run_id).first()
        if run:
            run.status = "running"
            db.commit()

        # Run sync simulation in thread pool so it doesn't block the event loop
        def _sync_run():
            return run_simulation(
                python_code=python_code,
                symbol=request.symbol,
                timeframe=request.timeframe,
                start_date=request.start_date,
                end_date=request.end_date,
                initial_capital=request.initial_capital,
                params=request.params or {},
                event_callback=emit,
                exchange=request.exchange,
            )

        summary = await loop.run_in_executor(None, _sync_run)

        # Update run with final stats
        run = db.query(SimulationRun).filter(SimulationRun.id == run_id).first()
        if run:
            run.status = "complete"
            run.total_signals = summary.get("total_signals", 0)
            run.skipped_signals = summary.get("skipped_signals", 0)
            run.total_trades = summary.get("total_trades", 0)
            run.win_rate_pct = summary.get("win_rate_pct", 0.0)
            run.total_return_pct = summary.get("total_return_pct", 0.0)
            run.skill_version_start = summary.get("skill_version_start", 0)
            run.skill_version_end = summary.get("skill_version_end", 0)
            run.completed_at = datetime.now(timezone.utc)
            db.commit()

    except Exception as e:
        logger.error(f"Simulation run {run_id} failed: {e}")
        emit("simulation_error", {"message": str(e)})
        run = db.query(SimulationRun).filter(SimulationRun.id == run_id).first()
        if run:
            run.status = "failed"
            run.error_message = str(e)
            db.commit()
    finally:
        if queue:
            asyncio.run_coroutine_threadsafe(
                queue.put(None),  # sentinel
                loop,
            )
        db.close()
