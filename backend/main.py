"""StrategyIQ Backend — FastAPI application entry point."""
import os
from contextlib import asynccontextmanager

# Load .env early so all modules see the environment variables
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"), override=False)
except ImportError:
    pass  # dotenv optional — fall back to OS env

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from db.database import create_tables
from api.routes import agent, backtest, history, simulation
from utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup/shutdown lifecycle."""
    logger.info("StrategyIQ backend starting up...")
    create_tables()
    logger.info("Database tables created/verified.")
    yield
    logger.info("StrategyIQ backend shutting down.")


app = FastAPI(
    title="StrategyIQ API",
    description="AI-powered trading strategy backtesting platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ───────────────────────────────────────────────────────────────────────
cors_origins_str = os.getenv("CORS_ORIGINS", "*")
cors_origins = [o.strip() for o in cors_origins_str.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global exception handler ───────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.method} {request.url}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)},
    )


# ── Routes ─────────────────────────────────────────────────────────────────────
app.include_router(agent.router)
app.include_router(backtest.router)
app.include_router(history.router)
app.include_router(simulation.router)


# ── Health endpoint ────────────────────────────────────────────────────────────
@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "strategyiq-backend",
        "version": "1.0.0",
    }


@app.get("/", tags=["root"])
async def root():
    return {"message": "StrategyIQ API — visit /docs for API documentation"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
