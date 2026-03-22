# StrategyIQ 🧠📊

AI-powered trading strategy backtesting platform. Paste any TradingView Pine Script, chat with an AI agent to modify it, run backtests across multiple timeframes, and get detailed performance analytics.

---

## Features

- **Pine Script Analysis** — Paste any TradingView Pine Script; AI reads and converts it to Python
- **Conversational Agent** — Chat to modify strategy: *"Change RSI to 21"*, *"Add a volume filter"*, *"Why did I lose in March?"*
- **Pine Script Generator** — Agent regenerates updated Pine Script after any modification
- **Multi-Timeframe Backtest** — Run same strategy on 1H, 4H, 1D simultaneously
- **Full Statistics** — Win rate, P&L, profit factor, Sharpe ratio, max drawdown, trade log
- **Equity Curve** — Interactive chart of portfolio value over time
- **History** — All past backtest runs saved and viewable

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 + Tailwind CSS + shadcn/ui |
| Backend | Python + FastAPI |
| AI Agent | Anthropic Claude API |
| Backtest Engine | VectorBT |
| Technical Indicators | ta (Python 3.9 compatible) |
| Data Source | CCXT (Binance historical OHLCV) |
| Database | SQLite via SQLAlchemy |
| Charts | Recharts |
| Code Editor | Monaco Editor (VSCode in browser) |

---

## Quick Start (Local)

### Prerequisites
- Python 3.9+
- Node.js 18+ and pnpm
- Anthropic API key

### 1. Backend

```bash
cd backend

# Create and configure .env
cp .env.example .env
# Edit .env and set your ANTHROPIC_API_KEY

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Backend runs at: http://localhost:8000

API docs: http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend

# Install dependencies
pnpm install

# Start dev server
NEXT_PUBLIC_API_URL=http://localhost:8000 pnpm dev
```

Frontend runs at: http://localhost:3000

---

## Docker (Recommended)

```bash
# Copy and configure env
cp backend/.env.example backend/.env
# Edit backend/.env — set ANTHROPIC_API_KEY

# Start both services
docker-compose up --build

# Or in background
docker-compose up -d --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default |
|----------|-------------|---------|
| `ANTHROPIC_API_KEY` | **Required** — Your Anthropic API key | — |
| `DATABASE_URL` | SQLite database path | `sqlite:///./strategyiq.db` |
| `OHLCV_CACHE_DIR` | Directory for cached OHLCV data | `./data/cache` |

---

## How to Use

### 1. Analyze a Strategy
1. Open the **Workspace** tab
2. Paste your Pine Script code into the Monaco editor
3. Click **Analyze Code**
4. The AI agent will explain the strategy and convert it to Python

### 2. Modify via Chat
- *"Change the RSI length from 14 to 21"*
- *"Add a Bollinger Band squeeze filter"*
- *"Make it more conservative — require 4 confluence instead of 3"*
- *"What indicators does this strategy use?"*
- *"Generate Pine Script for TradingView"*

### 3. Run Backtest
1. Go to the **Backtest** tab
2. Select symbol (e.g. BTCUSDT), timeframes, and date range
3. Configure capital, commission, slippage
4. Click **Run Backtest**
5. View equity curve, trade log, and full statistics

### 4. Analyze Results
- Ask the agent: *"Why did I have so many losses in August?"*
- Agent reads backtest results and provides specific insights
- View past runs in the **History** tab

---

## Project Structure

```
strategy-iq/
├── backend/
│   ├── agent/          ← AI agent (Claude API, prompts, conversation)
│   ├── api/routes/     ← FastAPI route handlers
│   ├── backtest/       ← VectorBT engine, data fetcher, stats
│   ├── db/             ← SQLAlchemy models, CRUD
│   ├── utils/          ← Logger
│   └── main.py         ← FastAPI app entry
├── frontend/
│   ├── app/            ← Next.js pages (workspace, backtest, history)
│   ├── components/     ← UI components (PineEditor, AgentChat, etc.)
│   └── lib/            ← API client, types, utilities
├── impl-plans/         ← Implementation plans
├── impl-logs/          ← Build logs
├── docker-compose.yml
└── README.md
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/api/agent/analyze` | Analyze Pine Script |
| POST | `/api/agent/chat` | Conversational agent |
| POST | `/api/agent/generate-pine` | Generate Pine Script from Python |
| GET | `/api/agent/session/{id}` | Get session state |
| POST | `/api/backtest/run` | Run backtest |
| GET | `/api/history` | List past runs |
| GET | `/api/history/{id}` | Get specific run |
| DELETE | `/api/history/{id}` | Delete run |
