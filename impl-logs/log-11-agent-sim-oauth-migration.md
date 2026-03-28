# Stage 11 — Agent Sim OAuth Migration

**Status:** ✅ Done  
**Date:** 2026-03-25

## What Was Built

- Replaced the Agent Sim transport in `backend/trading_agent/agent.py`
- Removed the hard runtime dependency on `ANTHROPIC_API_KEY` for the simulation agent path
- Migrated simulation agent execution to the same Claude Code OAuth token flow already used elsewhere in the project
- Added Claude CLI helper logic for:
  - `CLAUDE_CODE_OAUTH_TOKEN`
  - optional `CLAUDE_CODE_OAUTH_TOKEN_BACKUP`
  - rate-limit fallback to backup token
  - CLI execution and JSON extraction
- Rebuilt the simulation decision loop from Anthropic SDK tool-use blocks to a JSON-based iterative tool loop
- Preserved existing simulation behaviors:
  - `decide_trade()`
  - `hourly_check()`
  - `analyze_outcome()`
- Preserved existing tool executor integration with:
  - `read_skill_file`
  - `get_market_data`
  - `get_news`
  - `place_trade`
  - `skip_trade`
  - `adjust_trade`
  - `close_trade`
  - `update_skill_file`
  - `finish_analysis`

## Verification

- `python3 -m py_compile backend/trading_agent/agent.py` ✅
- Backend restarted successfully ✅
- `/health` returned healthy after restart ✅
- Direct TradingAgent initialization with dotenv-loaded OAuth env succeeded ✅
- Live dry-run of `decide_trade()` succeeded using Claude CLI OAuth tokens ✅
- Confirmed fallback to backup token when primary token is rate-limited ✅
- Confirmed prior `ANTHROPIC_API_KEY not set in environment` failure condition is eliminated for the simulation agent path ✅

## Decisions

- Kept the tool model and executor contract intact to minimize blast radius
- Used a strict single-JSON-response protocol for CLI-driven tool orchestration
- Stopped loop execution when terminal tools are called, preserving existing semantics
- Reused the same OAuth token fallback behavior already present in the main strategy agent

## Caveats

- The simulation agent no longer uses native Anthropic SDK structured tool blocks; it now relies on prompt-disciplined JSON responses from Claude CLI
- This is more portable within the current app auth model, but should be monitored for malformed model responses under unusual prompts
- The primary token is currently rate-limited in this environment; backup token fallback is actively being used

## Follow-ups

- Consider extracting shared Claude CLI OAuth helpers into a common backend utility module to remove duplication between `agent/strategy_agent.py` and `trading_agent/agent.py`
- Consider adding automated regression tests for the JSON tool loop with mocked Claude responses
