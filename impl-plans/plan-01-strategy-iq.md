# Implementation Plan 01 — StrategyIQ

**Project:** strategy-iq  
**Location:** /home/ec2-user/Projects/strategy-iq/  
**Purpose:** AI-powered trading strategy backtesting platform — paste Pine Script, chat with AI agent, run backtests, view results.

---

## Architecture

**Frontend:** Next.js 15 + Tailwind CSS v4 + shadcn/ui + Monaco Editor + Recharts  
**Backend:** Python 3.11 + FastAPI + Uvicorn  
**AI:** Anthropic Claude API (claude-3-5-sonnet)  
**Backtest Engine:** VectorBT + pandas_ta  
**Data Source:** CCXT (Binance/Bybit/OKX historical OHLCV)  
**Database:** SQLite via SQLAlchemy  
**Container:** Docker + docker-compose

---

## Stage Breakdown

### Stage 1 — Project Scaffolding ⏳
- Create directory structure: frontend/, backend/, impl-plans/, impl-logs/
- Create README.md with full setup/run instructions
- Create PROGRESS.md
- Create docker-compose.yml and docker-compose.dev.yml
- Create .gitignore

### Stage 2 — Backend Foundation ⏳
- FastAPI app with CORS, middleware, error handlers
- SQLAlchemy setup with SQLite
- Database models: BacktestRun, TradeLog, SessionCache
- Basic /health endpoint
- Structured logging with loguru
- .env.example with ANTHROPIC_API_KEY

### Stage 3 — Data Fetcher ⏳
- CCXT integration for Binance/Bybit/OKX
- fetch_ohlcv() with pagination for large date ranges
- Local file-based cache (parquet) to avoid re-fetching
- Data validation and normalization

### Stage 4 — AI Agent ⏳
- Anthropic Claude API integration
- StrategyAgent class with session-based conversation history
- analyze_pine_script() — understand and convert Pine Script → Python
- chat() — modify strategy, answer questions
- generate_pine_script() — Python strategy → Pine Script
- analyze_results() — post-backtest insights
- All system prompts in prompts.py

### Stage 5 — Backtest Engine ⏳
- VectorBT integration
- execute_backtest() — run signals through portfolio simulator
- Multi-timeframe runner (loop over timeframes)
- Stats calculator: total return, win rate, profit factor, Sharpe, drawdown, etc.
- Error handling with auto-fix via Claude (up to 3 retries)

### Stage 6 — Backend API Routes ⏳
- POST /api/agent/analyze — analyze Pine Script
- POST /api/agent/chat — conversational message
- POST /api/agent/generate-pine — generate Pine Script
- POST /api/backtest/run — run backtest
- GET /api/history — list past runs
- GET /api/history/{id} — get full run results
- DELETE /api/history/{id} — delete run

### Stage 7 — Frontend Foundation ⏳
- Next.js 15 with App Router, TypeScript, Tailwind v4
- shadcn/ui initialization
- Dark theme (trading app aesthetic)
- Root layout with sidebar navigation
- Pages: workspace, backtest, history
- lib/api.ts, lib/types.ts

### Stage 8 — Workspace Page ⏳
- Monaco editor for Pine Script input (dark theme)
- "Analyze Code" button → calls /api/agent/analyze
- Agent chat interface with message history
- Strategy Summary panel: name, pillars, parameters, Python code view
- Session UUID management

### Stage 9 — Backtest Config + Results Dashboard ⏳
- Backtest config form: symbol, exchange, timeframes (multi-select), date range, capital, commission
- "Run Backtest" button → calls /api/backtest/run
- Results dashboard with stats cards
- Equity curve (Recharts LineChart)
- Monthly P&L bar chart (Recharts BarChart)
- Trade log table with sortable columns
- Multi-timeframe comparison table
- AI analysis section

### Stage 10 — History Page + Polish ⏳
- History list: all past runs with key metrics
- Click to view full results of any past run
- Error/loading states throughout
- Responsive design
- Docker build verification
- Final README update

---

## Data Models

### BacktestRun
```
id, session_id, strategy_name, symbol, exchange, timeframes (JSON), 
start_date, end_date, initial_capital, commission, slippage,
python_code, pine_script, results (JSON), created_at
```

### TradeLog (embedded in results JSON for simplicity)
```
entry_time, exit_time, direction, entry_price, exit_price,
stop_loss, take_profit, pnl_usdt, pnl_pct, exit_reason
```

### SessionCache
```
session_id, strategy_name, python_code, pine_script, 
strategy_summary (JSON), chat_history (JSON), created_at, updated_at
```

---

## Key API Contracts

### POST /api/agent/analyze
Request: `{ session_id, pine_script }`  
Response: `{ summary, pillars, parameters, python_code, pine_script }`

### POST /api/agent/chat  
Request: `{ session_id, message, backtest_results? }`  
Response: `{ reply, python_code?, pine_script?, strategy_summary? }`

### POST /api/backtest/run
Request: `{ session_id, symbol, exchange, timeframes[], start_date, end_date, initial_capital, commission, slippage }`  
Response: `{ run_id, results: { [timeframe]: { stats, trades, equity_curve, monthly_pnl } }, ai_analysis }`

---

## Docker Plan
- backend: python:3.11-slim, port 8000
- frontend: node:20-alpine, port 3000
- Shared volume for SQLite DB
- Environment via .env files

---

## Notes
- VectorBT is heavy — install via `pip install vectorbt`
- pandas_ta for all indicator calculations
- CCXT fetches paginated OHLCV, cache to parquet files
- Monaco editor loaded lazily (no SSR) via `dynamic()`
- Session IDs generated client-side (UUID v4), stored in localStorage
