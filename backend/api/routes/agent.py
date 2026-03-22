"""Agent API routes: analyze Pine Script, chat, generate Pine Script."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from db.database import get_db
from db import crud
from agent.strategy_agent import StrategyAgent
from utils.logger import logger

router = APIRouter(prefix="/api/agent", tags=["agent"])


# ── Request / Response models ──────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    session_id: str
    pine_script: str


class AnalyzeResponse(BaseModel):
    session_id: str
    summary: str
    pillars: list[str]
    parameters: dict
    python_code: str
    pine_script: str


class ChatRequest(BaseModel):
    session_id: str
    message: str
    backtest_results: Optional[dict] = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    python_code: Optional[str] = None
    pine_script: Optional[str] = None
    strategy_summary: Optional[dict] = None
    has_code_update: bool = False


class GeneratePineRequest(BaseModel):
    session_id: str


class GeneratePineResponse(BaseModel):
    session_id: str
    pine_script: str


class SessionStateResponse(BaseModel):
    session_id: str
    strategy_name: str
    python_code: Optional[str] = None
    pine_script: Optional[str] = None
    strategy_summary: Optional[dict] = None
    chat_history: list[dict] = []


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_pine_script(request: AnalyzeRequest, db: Session = Depends(get_db)):
    """Analyze a Pine Script strategy and convert to Python."""
    if not request.pine_script.strip():
        raise HTTPException(status_code=400, detail="pine_script cannot be empty")
    if len(request.pine_script) > 50000:
        raise HTTPException(status_code=400, detail="pine_script is too long (max 50,000 chars)")

    try:
        agent = StrategyAgent(db=db, session_id=request.session_id)
        result = agent.analyze_pine_script(request.pine_script)
        return AnalyzeResponse(
            session_id=request.session_id,
            summary=result.get("summary", ""),
            pillars=result.get("pillars", []),
            parameters=result.get("parameters", {}),
            python_code=result.get("python_code", ""),
            pine_script=result.get("pine_script", request.pine_script),
        )
    except Exception as e:
        logger.error(f"Analyze failed for session {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """Send a chat message to the AI agent."""
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty")

    try:
        agent = StrategyAgent(db=db, session_id=request.session_id)
        result = agent.chat(
            message=request.message,
            backtest_results=request.backtest_results,
        )
        return ChatResponse(
            session_id=request.session_id,
            reply=result.get("reply", ""),
            python_code=result.get("python_code"),
            pine_script=result.get("pine_script"),
            strategy_summary=result.get("strategy_summary"),
            has_code_update=result.get("has_code_update", False),
        )
    except Exception as e:
        logger.error(f"Chat failed for session {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-pine", response_model=GeneratePineResponse)
async def generate_pine_script(request: GeneratePineRequest, db: Session = Depends(get_db)):
    """Generate Pine Script v5 from the current Python strategy."""
    try:
        agent = StrategyAgent(db=db, session_id=request.session_id)
        pine = agent.generate_pine_script()
        return GeneratePineResponse(session_id=request.session_id, pine_script=pine)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Generate Pine failed for session {request.session_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/session/{session_id}", response_model=SessionStateResponse)
async def get_session_state(session_id: str, db: Session = Depends(get_db)):
    """Get the current strategy state and chat history for a session."""
    session = crud.get_session(db, session_id)
    if not session:
        return SessionStateResponse(
            session_id=session_id,
            strategy_name="",
            chat_history=[],
        )
    return SessionStateResponse(
        session_id=session_id,
        strategy_name=session.strategy_name or "",
        python_code=session.python_code,
        pine_script=session.pine_script,
        strategy_summary=session.strategy_summary,
        chat_history=session.chat_history or [],
    )


@router.delete("/session/{session_id}")
async def clear_session(session_id: str, db: Session = Depends(get_db)):
    """Clear chat history and strategy state for a session."""
    crud.upsert_session(
        db, session_id,
        chat_history=[],
        python_code=None,
        pine_script=None,
        strategy_summary=None,
        strategy_name="",
    )
    return {"message": "Session cleared", "session_id": session_id}
