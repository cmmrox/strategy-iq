# Implementation Plan 02 — AI Trading Agent with Skill Learning (Simulated Live Mode)

**Project:** strategy-iq  
**Location:** /home/ec2-user/Projects/strategy-iq/  
**Feature:** Adaptive AI Trading Agent — signal-gated decision making, self-updating skill file,  
            live-simulation backtesting with full UI visibility.

---

## Overview

When the strategy generates a signal, instead of automatically placing a trade, a **Claude SDK  
AI Trading Agent** is triggered. The agent:

1. Reads its current **SKILL.md** (its accumulated trading knowledge)
2. Analyzes market data up to the signal bar (no future data — live simulation)
3. Analyzes higher-timeframe data for bias
4. Optionally pulls recent crypto news
5. Decides: **Place trade or Skip**
6. If placing: sets SL (mandatory) and optionally TP, possibly different from strategy suggestion
7. Every 1 simulated hour after trade is open: agent re-evaluates and adjusts SL/TP
8. When trade closes (SL/TP hit): agent analyzes outcome and **updates its SKILL.md**
9. All decisions and skill updates are streamed to the UI in real time

**Constraint:** Agent only ever sees OHLCV data up to the current simulation bar.  
This is a bar-by-bar live simulation — not a classic vectorized backtest.

---

## Architecture

```
Frontend (Next.js — /agent-sim page)
    ↕ SSE stream + REST
Backend (FastAPI)
    ├── trading_agent/
    │   ├── agent.py          ← Claude SDK agent (tool use loop)
    │   ├── tools.py          ← Agent tool definitions (market data, skill R/W, trade ops)
    │   ├── skill_manager.py  ← SKILL.md read/write + version history
    │   └── news_fetcher.py   ← Optional CryptoPanic free API
    ├── simulation/
    │   ├── sim_engine.py     ← Bar-by-bar simulation runner
    │   └── sim_portfolio.py  ← Virtual portfolio (positions, PnL, trade log)
    ├── api/routes/
    │   └── simulation.py     ← REST + SSE endpoints
    └── db/
        └── models.py         ← SimulationRun + SimulationEvent models (additions)
```

---

## Key Design Decisions

### 1. Claude SDK (not CLI subprocess)
Use `anthropic.Anthropic()` Python SDK with **tool use** (agentic loop).  
The agent calls tools (read market data, read skill file, place trade, etc.)  
and the loop continues until it calls `stop_deciding` or reaches max iterations.

```python
# Pattern used:
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=4096,
    system=AGENT_SYSTEM_PROMPT,
    tools=AGENT_TOOLS,
    messages=conversation,
)
# Loop while response.stop_reason == "tool_use"
```

### 2. SKILL.md — Agent's Living Knowledge File
Path: `backend/trading_agent/skills/SKILL.md`  
The agent reads this at the start of every decision and can update it after trades.  
Format is pure Markdown — sections the agent maintains itself.  
A `versions/` subfolder keeps snapshots: `SKILL_v001.md`, `SKILL_v002.md`, etc.  
The UI shows the current skill file and a diff of every update.

Initial SKILL.md template (agent starts from this, evolves it):
```markdown
# Trading Agent SKILL.md

## Version: 1 | Last Updated: (never)

## My Trading Philosophy
I am a disciplined swing trader. I take signals from a multi-confluence strategy
but apply my own judgment before entering. I always use a stop loss.

## Market Regime Recognition
(No data yet — will update after first trades)

## Entry Filters I Apply
(No data yet)

## Risk Management Rules
(No data yet)

## Patterns I Avoid
(No data yet)

## Patterns That Work Well
(No data yet)

## Recent Learnings
(No data yet)
```

### 3. Live Simulation — No Lookahead
The simulation engine iterates bars one at a time:
- At each bar, strategy `generate_signals()` is called on `df.iloc[:i+1]` (data up to current bar)
- Agent tools that fetch market data also receive only `df.iloc[:i+1]`
- The agent never receives or can infer future prices
- "1 hour check" = advance N bars (depending on timeframe) without placing new signals

### 4. Simulation Events (SSE Stream)
Every meaningful action emits an event stored in DB and streamed to the UI:

| Event Type | Trigger |
|---|---|
| `signal_generated` | Strategy fires a signal |
| `agent_thinking` | Agent tool calls in progress |
| `agent_decision` | Agent placed/skipped a trade, with reasoning |
| `trade_opened` | Trade placed with SL/TP |
| `hourly_check` | Agent evaluates open trade |
| `sl_tp_adjusted` | Agent changed SL or TP |
| `trade_closed` | SL or TP hit |
| `skill_updated` | Agent rewrote SKILL.md, with diff |
| `news_fetched` | News data pulled (optional) |
| `simulation_complete` | All bars processed |

### 5. Phase 2 Readiness (Live Binance)
The `sim_portfolio.py` will be written behind an interface `AbstractPortfolio` so  
Phase 2 can swap in a `LiveBinancePortfolio` with real order placement via CCXT  
without touching the agent logic.

---

## Stage Breakdown

---

### Stage 01 — SKILL.md Infrastructure + Skill Manager

**Files:**
- `backend/trading_agent/__init__.py`
- `backend/trading_agent/skills/SKILL.md` (initial template)
- `backend/trading_agent/skills/versions/` (directory, gitkeep)
- `backend/trading_agent/skill_manager.py`

**`skill_manager.py` responsibilities:**
- `read_skill() -> str` — Read current SKILL.md content
- `update_skill(new_content: str, reason: str) -> int` — Write new content, snapshot to versions/, return version number
- `get_version(n: int) -> str` — Read a specific version snapshot
- `get_diff(v_old: int, v_new: int) -> str` — Unified diff between two versions
- `list_versions() -> list[dict]` — Return [{version, timestamp, reason}]

**Acceptance:** Unit test: write → read → update → diff works correctly.

---

### Stage 02 — News Fetcher (Optional / Graceful Fallback)

**Files:**
- `backend/trading_agent/news_fetcher.py`

**Implementation:**
- Use CryptoPanic free API (no API key needed for basic feed)
- `fetch_news(date: str, symbol: str = "BTC") -> list[dict]`
- Returns list of: `{title, url, sentiment, published_at}`
- Filters to news within ±12h of the given date
- If API fails or returns nothing: return `[]` silently (optional feature)
- Cache results in memory dict by date (avoid re-fetching same day)

**Acceptance:** `fetch_news("2024-06-15")` returns articles or empty list, never raises.

---

### Stage 03 — Agent Tools Definition

**Files:**
- `backend/trading_agent/tools.py`

**Tool definitions (Anthropic SDK format):**

```python
AGENT_TOOLS = [
    {
        "name": "read_skill_file",
        "description": "Read your current SKILL.md trading knowledge file.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "update_skill_file",
        "description": "Update your SKILL.md with new trading insights. Call this after trade outcomes.",
        "input_schema": {
            "type": "object",
            "properties": {
                "new_content": {"type": "string", "description": "Full updated SKILL.md content"},
                "reason": {"type": "string", "description": "Why you are updating (e.g. 'after losing trade #5 — noticed false breakout pattern')"},
            },
            "required": ["new_content", "reason"],
        },
    },
    {
        "name": "get_market_data",
        "description": "Get OHLCV candles for a symbol up to the current simulation time. You cannot access future data.",
        "input_schema": {
            "type": "object",
            "properties": {
                "timeframe": {"type": "string", "description": "e.g. '1h', '4h', '1d'"},
                "bars": {"type": "integer", "description": "Number of recent bars to return (max 200)", "default": 50},
            },
            "required": ["timeframe"],
        },
    },
    {
        "name": "get_news",
        "description": "Fetch recent crypto news headlines for context. Returns empty list if unavailable.",
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Date string YYYY-MM-DD"},
            },
            "required": ["date"],
        },
    },
    {
        "name": "place_trade",
        "description": "Place a trade. Stop loss is mandatory. Take profit is optional.",
        "input_schema": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["long", "short"]},
                "stop_loss": {"type": "number", "description": "Price level for stop loss"},
                "take_profit": {"type": "number", "description": "Price level for take profit (optional)"},
                "reasoning": {"type": "string", "description": "Your reasoning for taking this trade"},
                "confidence": {"type": "integer", "description": "Confidence score 1-10"},
            },
            "required": ["direction", "stop_loss", "reasoning", "confidence"],
        },
    },
    {
        "name": "skip_trade",
        "description": "Skip this signal. No trade will be placed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "reasoning": {"type": "string", "description": "Why you are skipping this signal"},
            },
            "required": ["reasoning"],
        },
    },
    {
        "name": "adjust_trade",
        "description": "Adjust stop loss and/or take profit of the current open trade.",
        "input_schema": {
            "type": "object",
            "properties": {
                "stop_loss": {"type": "number", "description": "New stop loss price (or null to keep current)"},
                "take_profit": {"type": "number", "description": "New take profit price (or null to keep current)"},
                "reasoning": {"type": "string"},
            },
            "required": ["reasoning"],
        },
    },
    {
        "name": "close_trade",
        "description": "Manually close the current trade at current market price.",
        "input_schema": {
            "type": "object",
            "properties": {
                "reasoning": {"type": "string"},
            },
            "required": ["reasoning"],
        },
    },
]
```

---

### Stage 04 — Agent Core (Claude SDK Agentic Loop)

**Files:**
- `backend/trading_agent/agent.py`

**Class:** `TradingAgent`

**Three entry points (each runs a full agentic tool-use loop):**

#### `decide_trade(signal, current_bar, df_up_to_now, strategy_sl, strategy_tp) -> AgentDecision`
Called when strategy fires a signal.  
Agent receives: signal direction, current price, strategy's suggested SL/TP, recent market data.  
Must call either `place_trade` or `skip_trade` to end the loop.

#### `hourly_check(current_bar, df_up_to_now, open_trade) -> HourlyCheckResult`
Called every 1 simulated hour while a trade is open.  
Agent receives: current market state, current trade status (entry, SL, TP, unrealized PnL).  
May call `adjust_trade` or `close_trade` or do nothing.

#### `analyze_outcome(closed_trade, df_up_to_now, news) -> None`
Called when a trade closes (SL or TP hit, or manual close).  
Agent analyzes the outcome and must call `update_skill_file` with learnings.

**Agentic loop pattern:**
```python
def _run_loop(self, system: str, initial_message: str, context: dict) -> list[ToolCall]:
    messages = [{"role": "user", "content": initial_message}]
    tool_calls = []
    
    for _ in range(MAX_ITERATIONS):  # safety limit (e.g. 10)
        response = self.client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=4096,
            system=system,
            tools=AGENT_TOOLS,
            messages=messages,
        )
        
        if response.stop_reason == "end_turn":
            break
            
        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = self._execute_tool(block.name, block.input, context)
                    tool_calls.append(ToolCall(name=block.name, input=block.input, result=result))
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                    })
                    
                    # Terminating tools — stop after executing
                    if block.name in ("place_trade", "skip_trade"):
                        return tool_calls
            
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
    
    return tool_calls
```

**System prompt design:**  
The system prompt tells the agent:
- It is a disciplined crypto trader
- It must read its skill file first
- It sees data up to current bar only (no future)
- SL is mandatory when placing trades
- After losses AND wins it should look for patterns and update SKILL.md

---

### Stage 05 — Simulation Portfolio (Virtual Money Manager)

**Files:**
- `backend/simulation/sim_portfolio.py`
- `backend/simulation/__init__.py`

**Class:** `SimPortfolio`

**State it tracks:**
```python
@dataclass
class OpenTrade:
    id: str
    direction: str          # "long" | "short"
    entry_price: float
    entry_bar_index: int
    entry_time: datetime
    stop_loss: float
    take_profit: Optional[float]
    size: float             # position size in base currency
    reasoning: str
    confidence: int

@dataclass
class ClosedTrade:
    ...open_trade_fields...
    exit_price: float
    exit_time: datetime
    exit_bar_index: int
    exit_reason: str        # "stop_loss" | "take_profit" | "manual" | "signal_exit"
    pnl_usdt: float
    pnl_pct: float
    duration_bars: int
```

**Key methods:**
- `open_trade(direction, entry_price, sl, tp, reasoning, confidence, bar) -> OpenTrade`
- `update_sl_tp(sl=None, tp=None)` — adjust current open trade
- `close_trade(exit_price, reason, bar) -> ClosedTrade`
- `check_sl_tp(current_bar_high, current_bar_low, current_bar_close) -> Optional[str]`  
  Returns "stop_loss" | "take_profit" | None — checks if current bar hits SL/TP
- `has_open_trade() -> bool`
- `get_equity_curve() -> list[dict]`
- `get_summary_stats() -> dict`

**Position sizing:** Default = fixed fractional (e.g. 1% risk per trade based on SL distance).  
Formula: `size = (capital * risk_pct) / (entry - sl)` for longs.

---

### Stage 06 — Simulation Engine (Bar-by-Bar Runner)

**Files:**
- `backend/simulation/sim_engine.py`

**Class:** `SimulationEngine`

**Core algorithm:**
```
run_simulation(python_code, symbol, timeframe, start_date, end_date, capital, params):

1. Fetch full OHLCV dataframe (df)
2. Init SimPortfolio, TradingAgent, event emitter
3. Determine "hourly_interval" = bars_per_hour for this timeframe
   - 15m → 4 bars, 1h → 1 bar, 4h → 0.25 (every 4th check), etc.

4. For i = warmup_period to len(df):
   df_now = df.iloc[:i+1]         ← agent only sees up to here
   current_bar = df.iloc[i]

   a. CHECK SL/TP on open trade:
      hit = portfolio.check_sl_tp(bar.high, bar.low, bar.close)
      if hit:
        closed = portfolio.close_trade(hit_price, hit, current_bar)
        emit("trade_closed", closed)
        # Trigger outcome analysis (async)
        agent.analyze_outcome(closed, df_now, news=fetch_news(current_bar.date))
        # agent will call update_skill_file internally

   b. RUN STRATEGY SIGNAL (only if no open trade):
      if not portfolio.has_open_trade():
        signal_df = generate_signals(df_now, params)
        signal = signal_df.iloc[-1]["signal"]
        if signal != 0:
          emit("signal_generated", {bar, signal, strategy_sl, strategy_tp})
          decision = agent.decide_trade(signal, current_bar, df_now, strategy_sl, strategy_tp)
          emit("agent_decision", decision)
          if decision.action == "place":
            trade = portfolio.open_trade(...)
            emit("trade_opened", trade)

   c. HOURLY CHECK (if open trade and it's been 1 sim-hour since last check):
      if portfolio.has_open_trade() and is_hourly_checkpoint(i):
        result = agent.hourly_check(current_bar, df_now, portfolio.current_trade)
        emit("hourly_check", result)
        if result.adjusted:
          portfolio.update_sl_tp(result.new_sl, result.new_tp)
          emit("sl_tp_adjusted", result)

   d. EMIT portfolio equity snapshot every bar

5. emit("simulation_complete", summary_stats)
```

**Event emitter:** An async generator or callback that puts events into a queue  
which the SSE route reads from.

---

### Stage 07 — Database Models (Additions)

**Files:**
- `backend/db/models.py` (add two new models)

**`SimulationRun`:**
```
id, session_id, strategy_name, symbol, timeframe, start_date, end_date,
capital, params_json, status (running/complete/failed),
total_trades, win_rate_pct, total_return_pct, skill_version_start, skill_version_end,
created_at, completed_at
```

**`SimulationEvent`:**
```
id, simulation_run_id, event_type, bar_index, bar_time,
payload_json (the full event data),
created_at
```

---

### Stage 08 — API Routes

**Files:**
- `backend/api/routes/simulation.py`

**Endpoints:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/simulation/run` | Start a simulation run (returns run_id immediately, runs in background) |
| GET | `/api/simulation/{run_id}/status` | Get run status + summary stats |
| GET | `/api/simulation/{run_id}/events` | **SSE stream** — real-time event feed |
| GET | `/api/simulation/{run_id}/events/all` | Get all events (after run completes) |
| GET | `/api/simulation/skill/current` | Get current SKILL.md content |
| GET | `/api/simulation/skill/versions` | List all skill versions |
| GET | `/api/simulation/skill/diff/{v1}/{v2}` | Get diff between two skill versions |
| GET | `/api/simulation/runs` | List past simulation runs |
| DELETE | `/api/simulation/{run_id}` | Delete a run |

**SSE pattern:**
```python
@router.get("/{run_id}/events")
async def stream_events(run_id: int):
    async def event_generator():
        while True:
            event = await event_queue.get(run_id)
            if event is None:  # simulation complete sentinel
                break
            yield f"data: {json.dumps(event)}\n\n"
    return EventSourceResponse(event_generator())
```

**Background task pattern:**  
POST /run starts simulation in a `BackgroundTasks` task.  
Events are put into an in-memory asyncio queue keyed by run_id.  
SSE endpoint reads from that queue and flushes to client.

---

### Stage 09 — Frontend: Agent Simulation Page

**Files:**
- `frontend/app/agent-sim/page.tsx`
- `frontend/components/sim/SimConfig.tsx`
- `frontend/components/sim/EventFeed.tsx`
- `frontend/components/sim/SkillViewer.tsx`
- `frontend/components/sim/SimTradeChart.tsx`
- `frontend/components/sim/AgentStats.tsx`
- `frontend/lib/sim-api.ts`

**Page layout (4-panel):**

```
┌─────────────────────────────────────────────────────────────────┐
│  Sidebar: Agent Sim                                             │
├───────────────────┬─────────────────────┬───────────────────────┤
│                   │                     │                       │
│   Config Form     │   Live Event Feed   │   SKILL.md Viewer     │
│   (left panel)    │   (center panel)    │   (right panel)       │
│                   │                     │                       │
│ · Symbol          │ Scrollable list of  │ Current SKILL.md      │
│ · Timeframe       │ events in order:    │ shown as markdown     │
│ · Date range      │                     │                       │
│ · Capital         │ 🔔 Signal: LONG     │ [Version history]     │
│ · Params          │ 🤖 Thinking...      │ v1 → v2 → v3          │
│                   │ ✅ Trade Placed     │                       │
│ [Run Simulation]  │ ⏰ Hourly Check     │ [Show Diff v2→v3]     │
│                   │ 📚 Skill Updated    │                       │
├───────────────────┴─────────────────────┴───────────────────────┤
│                   Agent Performance Stats Bar                   │
│  Trades: 12 | Wins: 7 | Win%: 58% | Return: +14.2% | DD: -6%  │
└─────────────────────────────────────────────────────────────────┘
```

**Event Feed component:**  
Each event renders differently by type:
- `signal_generated` → yellow badge with signal direction + bar time
- `agent_thinking` → animated spinner + tool call names (e.g. "Reading skill file... Fetching 4h data...")
- `agent_decision` → blue card with ✅ Place / ⛔ Skip + agent's reasoning text
- `trade_opened` → green card: entry, SL, TP, confidence score
- `hourly_check` → clock icon + brief summary (kept/adjusted SL-TP)
- `sl_tp_adjusted` → orange card showing old → new values
- `trade_closed` → red/green card: P&L, exit reason
- `skill_updated` → purple card with version bump + collapsible diff

**SkillViewer component:**  
- Shows current SKILL.md rendered as markdown
- Dropdown to pick older versions
- Side-by-side or inline diff between versions (use a simple diff library)
- Highlights added/removed lines in green/red

**Sidebar integration:**  
Add "Agent Sim" entry to the existing `Sidebar.tsx`.

---

### Stage 10 — System Prompt Engineering

**Files:**
- `backend/trading_agent/prompts.py`

**Three system prompts:**

**`DECIDE_TRADE_PROMPT`:**
```
You are a disciplined AI crypto trading agent.
You have a SKILL.md file containing your accumulated trading knowledge — read it first.
You have been given a trade signal from a multi-confluence strategy.
Your job: decide whether to take this trade or skip it.

Rules:
- Always start by reading your SKILL.md
- Always fetch higher timeframe data (at least 4h or 1d) for bias confirmation
- Stop loss is MANDATORY if you place a trade
- Take profit is optional — you may trail via hourly checks instead
- Call place_trade or skip_trade to finalize your decision
- Include honest reasoning — this helps you learn

You only see data up to the current bar. You cannot see the future.
```

**`HOURLY_CHECK_PROMPT`:**
```
You are reviewing your currently open trade.
Check market conditions and decide if adjustments are needed.
You can adjust SL/TP, close the trade manually, or do nothing.
Reference your SKILL.md when making adjustments.
```

**`OUTCOME_ANALYSIS_PROMPT`:**
```
A trade just closed. Analyze what happened and update your SKILL.md.

When updating your skill file:
- Look for patterns: was this a false breakout? Low volume? Counter-trend news?
- Compare with past trades — do you see recurring winning/losing conditions?
- Update your skill file with specific, actionable insights
- Do NOT store raw trade numbers in the skill file — store behavioral patterns and rules
- Keep SKILL.md concise and actionable — this is your trading rulebook

You MUST call update_skill_file at the end of your analysis.
```

---

### Stage 11 — Wiring + Integration

**Files:**
- `backend/main.py` (add simulation router)
- `backend/requirements.txt` (add: `sse-starlette`, `anthropic`)
- `frontend/components/layout/Sidebar.tsx` (add Agent Sim link)

**Note on `anthropic` SDK:**  
The existing agent uses the `claude` CLI subprocess. The new trading agent uses  
`anthropic` Python SDK directly (`pip install anthropic`).  
Both coexist — no conflict.

---

## File Tree (New Files Only)

```
backend/
├── trading_agent/
│   ├── __init__.py
│   ├── agent.py              ← Claude SDK agentic loop
│   ├── tools.py              ← Tool definitions + executor
│   ├── skill_manager.py      ← SKILL.md R/W + versioning
│   ├── prompts.py            ← System prompts for agent
│   ├── news_fetcher.py       ← Optional CryptoPanic news
│   └── skills/
│       ├── SKILL.md          ← Agent's living knowledge file
│       └── versions/         ← Versioned snapshots
│           └── .gitkeep
├── simulation/
│   ├── __init__.py
│   ├── sim_engine.py         ← Bar-by-bar simulation runner
│   └── sim_portfolio.py      ← Virtual portfolio tracker
├── api/routes/
│   └── simulation.py         ← REST + SSE endpoints
└── db/
    └── models.py             ← +SimulationRun, +SimulationEvent

frontend/
├── app/
│   └── agent-sim/
│       └── page.tsx          ← Agent Simulation page
└── components/
    └── sim/
        ├── SimConfig.tsx     ← Config form
        ├── EventFeed.tsx     ← Real-time event list
        ├── SkillViewer.tsx   ← SKILL.md + diff viewer
        ├── SimTradeChart.tsx ← Chart with trade markers
        └── AgentStats.tsx    ← Summary stats bar
```

---

## Data Flow Diagram

```
User clicks [Run Simulation]
    │
    ▼
POST /api/simulation/run
    │
    ├─ Returns {run_id} immediately
    │
    └─ BackgroundTask starts SimulationEngine.run()
           │
           ▼
      Bar-by-Bar loop
           │
     ┌─────┴──────┐
     │ Signal?    │
     └─────┬──────┘
           │ YES
           ▼
    TradingAgent.decide_trade()
     ├─ Tool: read_skill_file()
     ├─ Tool: get_market_data("4h")
     ├─ Tool: get_news(date) [optional]
     └─ Tool: place_trade() OR skip_trade()
           │
           ▼
    emit → SimulationEvent DB
    emit → SSE queue
           │
           ▼
    Frontend EventFeed receives event
    (SSE GET /api/simulation/{id}/events)
           │
     ┌─────┴──────┐
     │ 1h check?  │
     └─────┬──────┘
           │
    TradingAgent.hourly_check()
     └─ Tool: adjust_trade() or nothing
           │
     ┌─────┴──────┐
     │ SL/TP hit? │
     └─────┬──────┘
           │ YES
    TradingAgent.analyze_outcome()
     └─ Tool: update_skill_file()  ← SKILL.md evolves
           │
           ▼
    emit("skill_updated", {version, diff})
           │
           ▼
    SkillViewer re-renders with new version
```

---

## Stage Summary

| Stage | Name | Complexity |
|-------|------|------------|
| 01 | SKILL.md Infrastructure + Skill Manager | Low |
| 02 | News Fetcher (Optional) | Low |
| 03 | Agent Tools Definition | Low |
| 04 | Agent Core — Claude SDK Agentic Loop | High |
| 05 | Simulation Portfolio | Medium |
| 06 | Simulation Engine — Bar-by-Bar | High |
| 07 | Database Models | Low |
| 08 | API Routes + SSE | Medium |
| 09 | Frontend — Agent Sim Page | High |
| 10 | System Prompt Engineering | Medium |
| 11 | Wiring + Integration | Low |

**Estimated total stages: 11**

---

## Dependencies to Add

**Backend:**
```
anthropic>=0.40.0        # Claude SDK (direct, not CLI)
sse-starlette>=2.1.0     # Server-Sent Events for FastAPI
```

**Frontend:**
```
# No new packages needed — SSE via native EventSource API
# Diff rendering: react-diff-viewer-continued (or custom inline diff)
```

---

## Phase 2 Readiness Notes

The following are designed to make live Binance trading (Phase 2) a clean addition:

1. `SimPortfolio` implements `AbstractPortfolio` interface — Phase 2 swaps in `LiveBinancePortfolio`
2. `sim_engine.py` simulation loop is separated from portfolio actions — can be replaced with a cron-triggered live loop
3. SKILL.md is persistent on disk — the same skill file carries over from simulation to live trading
4. SSE event structure is the same — same UI can monitor live trading in Phase 2
5. `news_fetcher.py` is already real-time — no changes needed for live

---

*Plan saved. Ready for implementation on request.*
