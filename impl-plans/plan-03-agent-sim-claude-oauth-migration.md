# Implementation Plan 03 — Agent Sim Claude Code OAuth Migration

**Project:** strategy-iq  
**Location:** /home/ec2-user/Projects/strategy-iq/  
**Feature:** Migrate Agent Sim from Anthropic SDK API-key auth to Claude Code OAuth token via Claude CLI.

## Objective

Remove the `ANTHROPIC_API_KEY` requirement from the Agent Simulation path and make it use the same Claude Code OAuth token flow already used by the main strategy agent.

## Scope

1. Replace Anthropic SDK usage in `backend/trading_agent/agent.py`
2. Rebuild tool orchestration using a JSON-based Claude CLI loop
3. Reuse existing tool executor and prompts where possible
4. Add robust parsing, retries, and error handling
5. Update progress/docs/logging notes where needed
6. Restart and verify simulation no longer fails with missing API key

## Stages

### Stage 01 — OAuth/CLI transport helper
- Add reusable helper(s) for Claude CLI invocation with OAuth token fallback
- Support `CLAUDE_CODE_OAUTH_TOKEN` + backup token
- Normalize error handling and output extraction

### Stage 02 — Replace simulation agent loop
- Remove direct `anthropic` SDK dependency from `backend/trading_agent/agent.py`
- Implement iterative JSON protocol:
  - assistant requests tool call
  - backend executes tool
  - tool result fed back into loop
  - assistant eventually returns final action/result
- Preserve current methods:
  - `decide_trade`
  - `hourly_check`
  - `analyze_outcome`

### Stage 03 — Reliability improvements
- Add invalid-response recovery
- Enforce allowed tool names and required fields
- Keep iteration cap and logging
- Ensure terminal tools stop the loop properly

### Stage 04 — Verification
- Restart backend
- Check health
- Trigger simulation path
- Confirm no `ANTHROPIC_API_KEY not set in environment` error remains

## Acceptance Criteria
- Agent Sim no longer requires `ANTHROPIC_API_KEY`
- Agent Sim uses Claude Code OAuth token env vars
- Simulation endpoints start normally
- Prior simulation failure is eliminated
- Existing main strategy agent behavior remains unchanged
