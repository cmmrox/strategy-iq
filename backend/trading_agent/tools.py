"""Agent tool definitions and executor for the Trading Agent."""
import json
from typing import Optional, Any
from datetime import datetime, timezone

from .skill_manager import read_skill, update_skill
from .news_fetcher import fetch_news

# Tool definitions for Claude SDK
AGENT_TOOLS = [
    {
        "name": "read_skill_file",
        "description": "Read your current SKILL.md trading knowledge file. Always call this first before making any decision.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "update_skill_file",
        "description": "Update your SKILL.md with new trading insights and patterns. Call after trade outcomes to refine your knowledge.",
        "input_schema": {
            "type": "object",
            "properties": {
                "new_content": {
                    "type": "string",
                    "description": "Full updated SKILL.md content (complete file, not just the changes)",
                },
                "reason": {
                    "type": "string",
                    "description": "Why you are updating (e.g. 'after losing trade #5 — identified false breakout pattern in low-volume conditions')",
                },
            },
            "required": ["new_content", "reason"],
        },
    },
    {
        "name": "get_market_data",
        "description": "Get recent OHLCV candles up to the current simulation bar. You cannot access future data.",
        "input_schema": {
            "type": "object",
            "properties": {
                "timeframe": {
                    "type": "string",
                    "description": "Timeframe to fetch: '15m', '1h', '4h', '1d'. Use higher TFs for bias.",
                },
                "bars": {
                    "type": "integer",
                    "description": "Number of recent bars to return (max 200, default 50)",
                    "default": 50,
                },
            },
            "required": ["timeframe"],
        },
    },
    {
        "name": "get_news",
        "description": "Fetch recent crypto news headlines for context. May return empty list if unavailable.",
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {
                    "type": "string",
                    "description": "Date to fetch news for (YYYY-MM-DD format)",
                },
            },
            "required": ["date"],
        },
    },
    {
        "name": "place_trade",
        "description": "Place a trade. Stop loss is MANDATORY. Take profit is optional (you can manage via hourly checks).",
        "input_schema": {
            "type": "object",
            "properties": {
                "direction": {
                    "type": "string",
                    "enum": ["long", "short"],
                    "description": "Trade direction",
                },
                "stop_loss": {
                    "type": "number",
                    "description": "Stop loss price level (mandatory)",
                },
                "take_profit": {
                    "type": "number",
                    "description": "Take profit price level (optional — leave out to manage manually)",
                },
                "reasoning": {
                    "type": "string",
                    "description": "Your full reasoning for taking this trade",
                },
                "confidence": {
                    "type": "integer",
                    "description": "Confidence score 1-10",
                    "minimum": 1,
                    "maximum": 10,
                },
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
                "reasoning": {
                    "type": "string",
                    "description": "Why you are skipping this signal",
                },
            },
            "required": ["reasoning"],
        },
    },
    {
        "name": "adjust_trade",
        "description": "Adjust the stop loss and/or take profit of the currently open trade.",
        "input_schema": {
            "type": "object",
            "properties": {
                "stop_loss": {
                    "type": "number",
                    "description": "New stop loss price (omit to keep current)",
                },
                "take_profit": {
                    "type": "number",
                    "description": "New take profit price (omit to keep current)",
                },
                "reasoning": {
                    "type": "string",
                    "description": "Why you are making this adjustment",
                },
            },
            "required": ["reasoning"],
        },
    },
    {
        "name": "close_trade",
        "description": "Manually close the current trade at the current market price.",
        "input_schema": {
            "type": "object",
            "properties": {
                "reasoning": {
                    "type": "string",
                    "description": "Why you are manually closing this trade",
                },
            },
            "required": ["reasoning"],
        },
    },
    {
        "name": "finish_analysis",
        "description": "Signal that you have finished analyzing the trade outcome and updated your skills.",
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Brief summary of your learnings from this trade",
                },
            },
            "required": ["summary"],
        },
    },
]


def execute_tool(
    tool_name: str,
    tool_input: dict,
    context: dict,
) -> Any:
    """
    Execute a tool call and return the result.
    Context contains: df_up_to_now, current_bar, primary_timeframe, open_trade (optional)
    """
    if tool_name == "read_skill_file":
        return {"content": read_skill()}

    elif tool_name == "update_skill_file":
        version = update_skill(
            new_content=tool_input["new_content"],
            reason=tool_input.get("reason", "Agent update"),
        )
        # Store skill update in context so caller can emit event
        context["skill_updated"] = {
            "version": version,
            "reason": tool_input.get("reason", "Agent update"),
            "new_content": tool_input["new_content"],
        }
        return {"success": True, "version": version, "message": f"Skill file updated to version {version}"}

    elif tool_name == "get_market_data":
        return _get_market_data(tool_input, context)

    elif tool_name == "get_news":
        date = tool_input.get("date", "")
        articles = fetch_news(date)
        return {"articles": articles, "count": len(articles)}

    elif tool_name == "place_trade":
        # Store decision in context
        context["trade_decision"] = {
            "action": "place",
            "direction": tool_input["direction"],
            "stop_loss": tool_input["stop_loss"],
            "take_profit": tool_input.get("take_profit"),
            "reasoning": tool_input["reasoning"],
            "confidence": tool_input["confidence"],
        }
        return {"success": True, "message": "Trade placement recorded"}

    elif tool_name == "skip_trade":
        context["trade_decision"] = {
            "action": "skip",
            "reasoning": tool_input["reasoning"],
        }
        return {"success": True, "message": "Trade skip recorded"}

    elif tool_name == "adjust_trade":
        context["adjustment"] = {
            "stop_loss": tool_input.get("stop_loss"),
            "take_profit": tool_input.get("take_profit"),
            "reasoning": tool_input["reasoning"],
        }
        return {"success": True, "message": "Adjustment recorded"}

    elif tool_name == "close_trade":
        context["manual_close"] = {
            "reasoning": tool_input["reasoning"],
        }
        return {"success": True, "message": "Manual close recorded"}

    elif tool_name == "finish_analysis":
        context["analysis_done"] = {
            "summary": tool_input["summary"],
        }
        return {"success": True, "message": "Analysis complete"}

    else:
        return {"error": f"Unknown tool: {tool_name}"}


def _get_market_data(tool_input: dict, context: dict) -> dict:
    """Resample/slice OHLCV data for the requested timeframe."""
    import pandas as pd

    timeframe = tool_input.get("timeframe", "1h")
    bars = min(int(tool_input.get("bars", 50)), 200)

    df_now = context.get("df_up_to_now")
    primary_tf: str = context.get("primary_timeframe", "1h")

    if df_now is None or len(df_now) == 0:
        return {"candles": [], "timeframe": timeframe, "count": 0}

    # Resample if different timeframe
    tf_resample_map = {
        "1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min",
        "1h": "1h", "2h": "2h", "4h": "4h", "6h": "6h",
        "12h": "12h", "1d": "1D",
    }

    resample_key = tf_resample_map.get(timeframe, timeframe)
    primary_key = tf_resample_map.get(primary_tf, primary_tf)

    try:
        if resample_key == primary_key or timeframe == primary_tf:
            df_tf = df_now.copy()
        else:
            df_tf = df_now.resample(resample_key).agg({
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }).dropna()
    except Exception:
        df_tf = df_now.copy()

    # Take last N bars
    df_slice = df_tf.tail(bars)

    candles = []
    for idx, row in df_slice.iterrows():
        candles.append({
            "time": str(idx),
            "open": round(float(row["open"]), 2),
            "high": round(float(row["high"]), 2),
            "low": round(float(row["low"]), 2),
            "close": round(float(row["close"]), 2),
            "volume": round(float(row["volume"]), 2),
        })

    return {
        "timeframe": timeframe,
        "count": len(candles),
        "candles": candles,
    }
