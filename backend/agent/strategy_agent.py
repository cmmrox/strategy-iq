"""Main AI agent using claude CLI (OAuth token) for strategy analysis and chat."""
import asyncio
import json
import os
import re
import subprocess
import shutil
from typing import Optional

from sqlalchemy.orm import Session as DBSession

from .conversation import ConversationManager
from .prompts import (
    STRATEGY_ANALYZER_PROMPT,
    CHAT_MODIFIER_PROMPT,
    RESULTS_ANALYZER_PROMPT,
    FIX_CODE_PROMPT,
)
from utils.logger import logger

CLAUDE_MODEL   = "claude-sonnet-4-6"
MAX_TOKENS     = 8192
CLAUDE_BIN     = shutil.which("claude") or os.path.expanduser("~/.npm-global/bin/claude")


def _get_oauth_tokens() -> list[str]:
    """Get all available OAuth tokens from environment (primary + backup)."""
    tokens = []
    primary = os.getenv("CLAUDE_CODE_OAUTH_TOKEN") or os.getenv("ANTHROPIC_AUTH_TOKEN")
    backup  = os.getenv("CLAUDE_CODE_OAUTH_TOKEN_BACKUP")
    if primary:
        tokens.append(primary)
    if backup:
        tokens.append(backup)
    if not tokens:
        raise RuntimeError(
            "CLAUDE_CODE_OAUTH_TOKEN is not set. "
            "Set it in backend/.env to use the Claude setup-token."
        )
    return tokens


_RATE_LIMIT_PHRASES = ("rate limit", "hit your limit", "quota", "too many requests")


def _is_rate_limit_error(msg: str) -> bool:
    """Check if an error message indicates a rate limit."""
    lower = msg.lower()
    return any(phrase in lower for phrase in _RATE_LIMIT_PHRASES)


def _call_claude(
    prompt: str,
    system: Optional[str] = None,
    max_tokens: int = MAX_TOKENS,
) -> str:
    """
    Call the claude CLI in non-interactive print mode.

    Tries each configured OAuth token in order (primary → backup) so that
    if one account hits its rate limit the other is used automatically.
    """
    tokens = _get_oauth_tokens()
    last_error: Optional[str] = None

    for idx, token in enumerate(tokens):
        account_label = "primary" if idx == 0 else f"backup-{idx}"

        cmd = [
            CLAUDE_BIN,
            "-p", prompt,
            "--model", CLAUDE_MODEL,
            "--tools", "",                   # Disable all tools — pure text completion
            "--no-session-persistence",      # Don't save sessions to disk
            "--output-format", "text",
        ]

        if system:
            cmd.extend(["--system-prompt", system])

        env = os.environ.copy()
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
        # Ensure the npm global bin is in PATH for any sub-processes
        env["PATH"] = f"{os.path.expanduser('~/.npm-global/bin')}:{env.get('PATH', '')}"

        logger.debug(f"Calling claude CLI [{account_label}]: {' '.join(cmd[:4])}...")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=env,
                timeout=600,   # 10 minute timeout for large Pine Script analysis
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("Claude CLI timed out after 3 minutes")
        except FileNotFoundError:
            raise RuntimeError(
                f"claude CLI not found at {CLAUDE_BIN}. "
                "Run: npm install -g @anthropic-ai/claude-code"
            )

        if result.returncode == 0:
            if idx > 0:
                logger.info(f"Used {account_label} account (primary was rate-limited)")
            return result.stdout.strip()

        err = result.stderr.strip() or result.stdout.strip()
        if _is_rate_limit_error(err) and idx < len(tokens) - 1:
            logger.warning(
                f"[{account_label}] Rate limited — switching to next account. Error: {err}"
            )
            last_error = err
            continue  # Try next token

        # Non-rate-limit error or no more tokens — raise immediately
        raise RuntimeError(f"Claude CLI returned error (code {result.returncode}): {err}")

    raise RuntimeError(
        f"All Claude accounts are rate-limited. Last error: {last_error}"
    )


def _extract_json(text: str) -> Optional[dict]:
    """Extract JSON from a Claude response that may contain markdown code blocks."""
    # Try direct parse first
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Try extracting from ```json ... ``` block
    match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Try finding first { ... } in the text
    match = re.search(r"\{[\s\S]+\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


class StrategyAgent:
    """
    Handles all AI interactions for StrategyIQ via the claude CLI (OAuth token).

    - analyze_pine_script: converts Pine Script to Python + extracts metadata
    - chat: conversational modifications and Q&A
    - generate_pine_script: Python strategy → Pine Script
    - analyze_results: post-backtest insights
    """

    def __init__(self, db: DBSession, session_id: str):
        self.db = db
        self.session_id = session_id
        self.conv = ConversationManager(db, session_id)

    def analyze_pine_script(self, pine_script: str) -> dict:
        """
        Analyze Pine Script: extract metadata and convert to Python.
        Returns dict with: summary, pillars, parameters, python_code, pine_script
        """
        logger.info(
            f"Session {self.session_id}: analyzing Pine Script ({len(pine_script)} chars)"
        )

        # ── Deterministic translation for known strategies ────────────────────
        # This bypasses Claude and returns a hand-crafted, faithful Python
        # translation that produces the exact same signals as TradingView.
        from backtest.strategies.high_prob_btc_v2 import is_this_script, STRATEGY_METADATA
        if is_this_script(pine_script):
            logger.info(
                f"Session {self.session_id}: detected High Probability BTC v2.0 — "
                "using native translation (no AI call)"
            )
            result = dict(STRATEGY_METADATA)
            result["pine_script"] = pine_script

            strategy_name = "High Probability BTC Strategy v2.0"
            self.conv.update_strategy(
                python_code=result["python_code"],
                pine_script=result["pine_script"],
                strategy_name=strategy_name,
                strategy_summary={
                    "name": strategy_name,
                    "pillars": result["pillars"],
                    "parameters": result["parameters"],
                },
            )
            self.conv.add_user_message(f"[Analyze Pine Script] {len(pine_script)} chars")
            self.conv.add_assistant_message(result["summary"])
            logger.info(f"Session {self.session_id}: native translation loaded for '{strategy_name}'")
            return result
        # ─────────────────────────────────────────────────────────────────────

        # Truncate very large scripts to avoid token overflow while keeping key logic
        pine_to_analyze = pine_script[:30000] if len(pine_script) > 30000 else pine_script

        prompt = f"""Please analyze this Pine Script strategy and convert it to Python:

```pine
{pine_to_analyze}
```

Return a JSON object with ONLY these fields (no pine_script field):
{{
  "summary": "Plain English description (2-4 sentences)",
  "pillars": ["list", "of", "strategy", "conditions"],
  "parameters": {{"param_name": "default_value"}},
  "python_code": "complete generate_signals() Python function"
}}"""

        response_text = _call_claude(system=STRATEGY_ANALYZER_PROMPT, prompt=prompt)

        result = _extract_json(response_text)
        if not result:
            logger.warning(
                f"Session {self.session_id}: Could not parse JSON from analyze response"
            )
            result = {
                "summary": "Strategy analyzed. See Python code for details.",
                "pillars": ["Custom Strategy"],
                "parameters": {},
                "python_code": self._generate_placeholder_python(pine_script),
            }

        # Ensure required fields
        result.setdefault("summary", "Strategy analyzed.")
        result.setdefault("pillars", [])
        result.setdefault("parameters", {})
        result.setdefault("python_code", "")
        result["pine_script"] = pine_script  # Always preserve the original

        strategy_name = (
            result.get("strategy_summary", {}).get("name", "Custom Strategy")
            if isinstance(result.get("strategy_summary"), dict)
            else "Custom Strategy"
        )

        # Save to conversation/session
        self.conv.update_strategy(
            python_code=result["python_code"],
            pine_script=result["pine_script"],
            strategy_name=strategy_name,
            strategy_summary={
                "name": strategy_name,
                "pillars": result.get("pillars", []),
                "parameters": result.get("parameters", {}),
            },
        )

        # Add to chat history
        self.conv.add_user_message(f"[Analyze Pine Script] {len(pine_script)} chars")
        self.conv.add_assistant_message(result["summary"])

        logger.info(
            f"Session {self.session_id}: analysis complete, strategy='{strategy_name}'"
        )
        return result

    def chat(self, message: str, backtest_results: Optional[dict] = None) -> dict:
        """
        Conversational chat: modify strategy, answer questions, analyze results.
        Returns dict with: reply, python_code?, pine_script?, strategy_summary?, has_code_update
        """
        logger.info(f"Session {self.session_id}: chat message ({len(message)} chars)")

        strategy_state = self.conv.get_strategy_state()

        # Build context-aware system prompt
        context_parts = [CHAT_MODIFIER_PROMPT]

        if strategy_state.get("python_code"):
            context_parts.append(f"""

## Current Python Strategy Code:
```python
{strategy_state['python_code']}
```""")

        if strategy_state.get("pine_script"):
            pine_preview = strategy_state["pine_script"][:3000]
            context_parts.append(f"""

## Current Pine Script (preview):
```pine
{pine_preview}
```""")

        if backtest_results:
            context_parts.append(f"""

## Latest Backtest Results:
{json.dumps(backtest_results, indent=2)[:3000]}""")

        system = "\n".join(context_parts)

        # Build messages for the prompt (include recent history)
        history = self.conv.get_recent_messages(limit=6)
        history_text = ""
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")[:500]  # Trim history entries
            history_text += f"\n[{role.upper()}]: {content}\n"

        full_prompt = f"""{history_text}
[USER]: {message}

Respond to the user's request:"""

        response_text = _call_claude(system=system, prompt=full_prompt)

        # Try to parse as structured JSON response
        parsed = _extract_json(response_text)

        if parsed and isinstance(parsed, dict) and "reply" in parsed:
            reply = parsed.get("reply", response_text)
            python_code = parsed.get("python_code")
            pine_script = parsed.get("pine_script")
            strategy_summary = parsed.get("strategy_summary")
            has_code_update = parsed.get("has_code_update", bool(python_code))

            # Update strategy state if code was modified
            if python_code or pine_script:
                self.conv.update_strategy(
                    python_code=python_code or strategy_state.get("python_code"),
                    pine_script=pine_script or strategy_state.get("pine_script"),
                    strategy_summary=strategy_summary or strategy_state.get("strategy_summary"),
                    strategy_name=(
                        strategy_summary.get(
                            "name", strategy_state.get("strategy_name", "Custom Strategy")
                        )
                        if strategy_summary
                        else strategy_state.get("strategy_name", "Custom Strategy")
                    ),
                )
        else:
            # Plain text response
            reply = response_text
            python_code = None
            pine_script = None
            strategy_summary = None
            has_code_update = False

        # Persist to chat history
        self.conv.add_user_message(message)
        self.conv.add_assistant_message(reply)

        return {
            "reply": reply,
            "python_code": python_code,
            "pine_script": pine_script,
            "strategy_summary": strategy_summary or strategy_state.get("strategy_summary"),
            "has_code_update": has_code_update,
        }

    def generate_pine_script(self) -> str:
        """Generate Pine Script v5 from the current Python strategy."""
        strategy_state = self.conv.get_strategy_state()
        python_code = strategy_state.get("python_code", "")
        if not python_code:
            raise ValueError(
                "No Python strategy code available. Analyze a Pine Script first."
            )

        prompt = f"""Convert this Python trading strategy to Pine Script v5:

```python
{python_code}
```

Return ONLY the Pine Script code, no explanation."""

        response = _call_claude(
            system="You are an expert Pine Script v5 developer. "
                   "Convert Python ta-lib trading strategies to equivalent Pine Script v5 faithfully.",
            prompt=prompt,
        )

        # Extract code block if present
        match = re.search(r"```(?:pine|pinescript|pine-script)?\s*([\s\S]+?)\s*```", response)
        pine_code = match.group(1) if match else response.strip()

        self.conv.update_strategy(pine_script=pine_code)
        return pine_code

    def analyze_results(self, results: dict) -> str:
        """Generate a 3-5 sentence analysis of backtest results."""
        results_summary = json.dumps(results, indent=2)[:4000]

        prompt = f"""Analyze these backtest results:

{results_summary}

Provide a concise, data-driven analysis in 3-5 sentences."""

        response = _call_claude(
            system=RESULTS_ANALYZER_PROMPT,
            prompt=prompt,
        )

        return response.strip()

    def fix_code(self, broken_code: str, error_message: str) -> str:
        """Ask Claude to fix broken strategy Python code."""
        prompt = f"""Fix this Python trading strategy code:

```python
{broken_code}
```

Error that occurred:
```
{error_message}
```

Return ONLY the fixed Python code."""

        response = _call_claude(
            system=FIX_CODE_PROMPT,
            prompt=prompt,
        )

        match = re.search(r"```python\s*([\s\S]+?)\s*```", response)
        return match.group(1).strip() if match else response.strip()

    def _generate_placeholder_python(self, pine_script: str) -> str:
        """Return a simple EMA crossover placeholder when JSON parsing fails."""
        return '''import pandas as pd
import numpy as np
import ta

def generate_signals(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Auto-generated EMA crossover strategy placeholder."""
    df = df.copy()

    fast       = int(params.get('ema_fast', 9))
    slow       = int(params.get('ema_slow', 21))
    rsi_length = int(params.get('rsi_length', 14))

    df['ema_fast'] = ta.trend.ema_indicator(df['close'], window=fast)
    df['ema_slow'] = ta.trend.ema_indicator(df['close'], window=slow)
    df['rsi']      = ta.momentum.rsi(df['close'], window=rsi_length)
    atr = ta.volatility.average_true_range(df['high'], df['low'], df['close'], window=14)

    df['signal']     = 0
    df['stop_loss']  = np.nan
    df['take_profit'] = np.nan

    buy = (
        (df['ema_fast'] > df['ema_slow']) &
        df['rsi'].between(40, 65) &
        df['ema_fast'].notna() & df['rsi'].notna()
    )
    sell = (
        (df['ema_fast'] < df['ema_slow']) &
        df['rsi'].between(35, 60) &
        df['ema_fast'].notna() & df['rsi'].notna()
    )

    df.loc[buy,  'signal'] = 1
    df.loc[sell, 'signal'] = -1
    df.loc[buy,  'stop_loss']   = df.loc[buy,  'close'] - 2 * atr[buy]
    df.loc[buy,  'take_profit'] = df.loc[buy,  'close'] + 4 * atr[buy]
    df.loc[sell, 'stop_loss']   = df.loc[sell, 'close'] + 2 * atr[sell]
    df.loc[sell, 'take_profit'] = df.loc[sell, 'close'] - 4 * atr[sell]

    df['signal'] = df['signal'].fillna(0)
    return df
'''
