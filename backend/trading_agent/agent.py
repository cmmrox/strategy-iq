"""AI Trading Agent using Claude CLI (OAuth token) with JSON-based tool loop."""
import json
import os
import re
import shutil
import subprocess
from typing import Optional, Any
from dataclasses import dataclass, field

from .tools import AGENT_TOOLS, execute_tool
from .prompts import DECIDE_TRADE_PROMPT, HOURLY_CHECK_PROMPT, OUTCOME_ANALYSIS_PROMPT
from utils.logger import logger

CLAUDE_MODEL = os.getenv("TRADING_AGENT_MODEL", "claude-sonnet-4-6")
MAX_ITERATIONS = 12  # safety limit per agentic loop
MAX_TOKENS = 4096
CLAUDE_BIN = shutil.which("claude") or os.path.expanduser("~/.npm-global/bin/claude")


@dataclass
class TradeDecision:
    action: str  # "place" | "skip"
    direction: Optional[str] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    reasoning: str = ""
    confidence: int = 5
    tool_calls: list = field(default_factory=list)
    skill_updated: Optional[dict] = None


@dataclass
class HourlyCheckResult:
    adjusted: bool = False
    manual_close: bool = False
    new_sl: Optional[float] = None
    new_tp: Optional[float] = None
    reasoning: str = ""
    tool_calls: list = field(default_factory=list)
    skill_updated: Optional[dict] = None


@dataclass
class OutcomeAnalysisResult:
    summary: str = ""
    skill_updated: Optional[dict] = None
    tool_calls: list = field(default_factory=list)


_RATE_LIMIT_PHRASES = ("rate limit", "hit your limit", "quota", "too many requests")


def _is_rate_limit_error(msg: str) -> bool:
    lower = msg.lower()
    return any(phrase in lower for phrase in _RATE_LIMIT_PHRASES)


def _get_oauth_tokens() -> list[str]:
    """Get all available OAuth tokens from environment (primary + backup)."""
    tokens = []
    primary = os.getenv("CLAUDE_CODE_OAUTH_TOKEN") or os.getenv("ANTHROPIC_AUTH_TOKEN")
    backup = os.getenv("CLAUDE_CODE_OAUTH_TOKEN_BACKUP")
    if primary:
        tokens.append(primary)
    if backup:
        tokens.append(backup)
    if not tokens:
        raise RuntimeError(
            "Claude Code OAuth token is not set. "
            "Set CLAUDE_CODE_OAUTH_TOKEN in backend/.env to use Agent Sim."
        )
    return tokens


def _call_claude(prompt: str, system: Optional[str] = None, max_tokens: int = MAX_TOKENS) -> str:
    """Call the Claude CLI in non-interactive print mode using OAuth tokens."""
    tokens = _get_oauth_tokens()
    last_error: Optional[str] = None

    for idx, token in enumerate(tokens):
        account_label = "primary" if idx == 0 else f"backup-{idx}"
        cmd = [
            CLAUDE_BIN,
            "-p", prompt,
            "--model", CLAUDE_MODEL,
            "--tools", "",
            "--no-session-persistence",
            "--output-format", "text",
        ]
        if system:
            cmd.extend(["--system-prompt", system])

        env = os.environ.copy()
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
        env["PATH"] = f"{os.path.expanduser('~/.npm-global/bin')}:{env.get('PATH', '')}"

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=env,
                timeout=600,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("Claude CLI timed out during Agent Sim call")
        except FileNotFoundError:
            raise RuntimeError(
                f"claude CLI not found at {CLAUDE_BIN}. "
                "Run: npm install -g @anthropic-ai/claude-code"
            )

        if result.returncode == 0:
            if idx > 0:
                logger.info(f"Trading agent used {account_label} account (primary was rate-limited)")
            return result.stdout.strip()

        err = result.stderr.strip() or result.stdout.strip()
        if _is_rate_limit_error(err) and idx < len(tokens) - 1:
            logger.warning(f"[{account_label}] Rate limited — switching to next account. Error: {err}")
            last_error = err
            continue

        raise RuntimeError(f"Claude CLI returned error (code {result.returncode}): {err}")

    raise RuntimeError(f"All Claude accounts are rate-limited. Last error: {last_error}")


def _extract_json(text: str) -> Optional[dict]:
    """Extract JSON from a Claude response that may contain markdown code blocks."""
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    match = re.search(r"\{[\s\S]+\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def _tool_specs_text() -> str:
    specs = []
    for tool in AGENT_TOOLS:
        specs.append({
            "name": tool["name"],
            "description": tool.get("description", ""),
            "input_schema": tool.get("input_schema", {}),
        })
    return json.dumps(specs, indent=2)


class TradingAgent:
    """Claude CLI-based trading agent with JSON tool loop and skill learning."""

    def __init__(self):
        # Validate auth availability early so failures are clear.
        _get_oauth_tokens()

    def decide_trade(
        self,
        signal: int,
        current_bar: Any,
        df_up_to_now: Any,
        strategy_sl: Optional[float],
        strategy_tp: Optional[float],
        primary_timeframe: str = "1h",
    ) -> TradeDecision:
        """Decide whether to place or skip a trade signal."""
        direction_str = "LONG (buy)" if signal == 1 else "SHORT (sell)"
        current_price = float(current_bar["close"])
        bar_time = str(current_bar.name) if hasattr(current_bar, "name") else str(current_bar.get("time", ""))

        initial_message = f"""A trading signal has just been generated.

Signal: {direction_str}
Current Price: ${current_price:,.2f}
Bar Time: {bar_time}
Strategy Suggested Stop Loss: {f'${strategy_sl:,.2f}' if strategy_sl else 'Not provided'}
Strategy Suggested Take Profit: {f'${strategy_tp:,.2f}' if strategy_tp else 'Not provided'}

Analyze this signal and decide: place the trade or skip it.
Start by reading your skill file, then check market data."""

        context = {
            "df_up_to_now": df_up_to_now,
            "current_bar": current_bar,
            "primary_timeframe": primary_timeframe,
        }

        tool_calls = self._run_loop(
            system=DECIDE_TRADE_PROMPT,
            initial_message=initial_message,
            context=context,
            terminal_tools={"place_trade", "skip_trade"},
            final_mode="decision",
        )

        decision = context.get("trade_decision", {"action": "skip", "reasoning": "Agent did not call place_trade or skip_trade"})
        return TradeDecision(
            action=decision["action"],
            direction=decision.get("direction"),
            stop_loss=decision.get("stop_loss"),
            take_profit=decision.get("take_profit"),
            reasoning=decision.get("reasoning", ""),
            confidence=decision.get("confidence", 5),
            tool_calls=tool_calls,
            skill_updated=context.get("skill_updated"),
        )

    def hourly_check(
        self,
        current_bar: Any,
        df_up_to_now: Any,
        open_trade: dict,
        primary_timeframe: str = "1h",
    ) -> HourlyCheckResult:
        """Review and optionally adjust an open trade."""
        current_price = float(current_bar["close"])
        bar_time = str(current_bar.name) if hasattr(current_bar, "name") else str(current_bar.get("time", ""))

        entry = open_trade.get("entry_price", 0)
        direction = open_trade.get("direction", "long")
        current_sl = open_trade.get("stop_loss", 0)
        current_tp = open_trade.get("take_profit")
        unrealized_pnl = (current_price - entry) if direction == "long" else (entry - current_price)
        unrealized_pct = (unrealized_pnl / entry * 100) if entry > 0 else 0

        initial_message = f"""Hourly trade review.

Open Trade Status:
- Direction: {direction.upper()}
- Entry Price: ${entry:,.2f}
- Current Price: ${current_price:,.2f}
- Current Stop Loss: ${current_sl:,.2f}
- Current Take Profit: {f'${current_tp:,.2f}' if current_tp else 'Not set'}
- Unrealized P&L: {unrealized_pct:+.2f}%
- Bar Time: {bar_time}

Review current market conditions and decide if any adjustments are needed.
Only call adjust_trade or close_trade if action is warranted."""

        context = {
            "df_up_to_now": df_up_to_now,
            "current_bar": current_bar,
            "primary_timeframe": primary_timeframe,
        }

        tool_calls = self._run_loop(
            system=HOURLY_CHECK_PROMPT,
            initial_message=initial_message,
            context=context,
            terminal_tools={"adjust_trade", "close_trade"},
            final_mode="hourly",
        )

        adj = context.get("adjustment")
        manual_close = context.get("manual_close")

        return HourlyCheckResult(
            adjusted=bool(adj),
            manual_close=bool(manual_close),
            new_sl=adj.get("stop_loss") if adj else None,
            new_tp=adj.get("take_profit") if adj else None,
            reasoning=(adj or manual_close or {}).get("reasoning", ""),
            tool_calls=tool_calls,
            skill_updated=context.get("skill_updated"),
        )

    def analyze_outcome(
        self,
        closed_trade: dict,
        df_up_to_now: Any,
        news: Optional[list] = None,
        primary_timeframe: str = "1h",
    ) -> OutcomeAnalysisResult:
        """Analyze a closed trade and update skill file."""
        pnl = closed_trade.get("pnl_usdt", 0)
        pnl_pct = closed_trade.get("pnl_pct", 0)
        outcome = "WIN ✅" if pnl > 0 else "LOSS ❌"
        exit_reason = closed_trade.get("exit_reason", "unknown")

        news_text = ""
        if news:
            headlines = [f"- {a['title']}" for a in news[:5]]
            news_text = "\n\nRelevant News at time of trade:\n" + "\n".join(headlines)

        initial_message = f"""Trade just closed — analyze the outcome and update your skills.

Trade Summary:
- Direction: {closed_trade.get('direction', 'unknown').upper()}
- Entry: ${closed_trade.get('entry_price', 0):,.2f}
- Exit: ${closed_trade.get('exit_price', 0):,.2f}
- Stop Loss was: ${closed_trade.get('stop_loss', 0):,.2f}
- Take Profit was: {f"${closed_trade.get('take_profit'):,.2f}" if closed_trade.get('take_profit') else 'Not set'}
- Exit Reason: {exit_reason}
- P&L: {pnl_pct:+.2f}% (${pnl:+,.2f})
- Outcome: {outcome}{news_text}

Analyze what happened, identify patterns, and update your SKILL.md with specific learnings.
You MUST call update_skill_file and then finish_analysis."""

        context = {
            "df_up_to_now": df_up_to_now,
            "current_bar": None,
            "primary_timeframe": primary_timeframe,
        }

        tool_calls = self._run_loop(
            system=OUTCOME_ANALYSIS_PROMPT,
            initial_message=initial_message,
            context=context,
            terminal_tools={"finish_analysis"},
            final_mode="analysis",
        )

        analysis = context.get("analysis_done", {"summary": "Analysis completed"})
        return OutcomeAnalysisResult(
            summary=analysis.get("summary", ""),
            skill_updated=context.get("skill_updated"),
            tool_calls=tool_calls,
        )

    def _run_loop(
        self,
        system: str,
        initial_message: str,
        context: dict,
        terminal_tools: set,
        final_mode: str,
    ) -> list[dict]:
        """Run a Claude CLI JSON-driven tool loop."""
        conversation: list[dict] = [
            {"role": "user", "content": initial_message}
        ]
        all_tool_calls = []

        loop_protocol = f"""
You are operating in a strict JSON tool loop.

Available tools:
{_tool_specs_text()}

On every turn, respond with EXACTLY one JSON object and nothing else.

If you want to call a tool, respond in this format:
{{
  "type": "tool_call",
  "tool": "tool_name",
  "input": {{ ... }}
}}

If you are done, respond in this format:
{{
  "type": "final",
  "message": "short explanation of what you decided or completed"
}}

Rules:
- Never output markdown.
- Never output multiple JSON objects.
- Only use the listed tools.
- For decision completion, you must call one of the required terminal tools before finalizing when needed.
- After tool results are provided, continue reasoning based only on the available context.
"""

        for iteration in range(MAX_ITERATIONS):
            prompt = self._build_loop_prompt(conversation, iteration, final_mode, terminal_tools)
            try:
                response_text = _call_claude(prompt=prompt, system=system + "\n\n" + loop_protocol)
            except Exception as e:
                logger.error(f"Trading agent Claude CLI error: {e}")
                break

            parsed = _extract_json(response_text)
            if not parsed or not isinstance(parsed, dict):
                logger.warning(f"Trading agent returned non-JSON/invalid JSON at iteration {iteration}: {response_text[:300]}")
                conversation.append({
                    "role": "system",
                    "content": "Previous response was invalid because it was not parseable JSON. Return exactly one valid JSON object."
                })
                continue

            response_type = parsed.get("type")
            if response_type == "tool_call":
                tool_name = parsed.get("tool")
                tool_input = parsed.get("input", {})

                if not tool_name or not any(t["name"] == tool_name for t in AGENT_TOOLS):
                    logger.warning(f"Trading agent requested invalid tool: {tool_name}")
                    conversation.append({
                        "role": "system",
                        "content": f"Invalid tool '{tool_name}'. Use only the allowed tools."
                    })
                    continue

                logger.debug(f"Agent calling tool: {tool_name} with {json.dumps(tool_input)[:200]}")
                result = execute_tool(tool_name, tool_input, context)
                all_tool_calls.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "result": result,
                })

                conversation.append({
                    "role": "assistant",
                    "content": json.dumps(parsed),
                })
                conversation.append({
                    "role": "user",
                    "content": json.dumps({
                        "tool_result_for": tool_name,
                        "result": result,
                    }),
                })

                if tool_name in terminal_tools:
                    logger.debug("Agent hit terminal tool, stopping loop")
                    break

            elif response_type == "final":
                logger.debug(f"Agent loop finalized at iteration {iteration}: {parsed.get('message', '')[:120]}")
                break
            else:
                logger.warning(f"Trading agent returned unsupported response type: {response_type}")
                conversation.append({
                    "role": "system",
                    "content": "Unsupported response type. Return either {\"type\": \"tool_call\", ...} or {\"type\": \"final\", ...}."
                })

        return all_tool_calls

    def _build_loop_prompt(self, conversation: list[dict], iteration: int, final_mode: str, terminal_tools: set) -> str:
        terminal_tools_text = ", ".join(sorted(terminal_tools)) if terminal_tools else "(none required)"
        return (
            f"Iteration: {iteration + 1}/{MAX_ITERATIONS}\n"
            f"Mode: {final_mode}\n"
            f"Required terminal tools: {terminal_tools_text}\n\n"
            f"Conversation so far:\n{json.dumps(conversation, indent=2, default=str)}\n\n"
            "Respond now with exactly one JSON object."
        )
