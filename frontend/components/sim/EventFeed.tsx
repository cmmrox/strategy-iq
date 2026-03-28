"use client";

import { useEffect, useRef, useState } from "react";
import type { SimEvent } from "@/lib/sim-api";

interface EventFeedProps {
  events: SimEvent[];
  onSkillUpdateClick?: (version: number) => void;
}

function formatPrice(p: unknown): string {
  if (typeof p !== "number") return String(p ?? "");
  return `$${p.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function ToolCallBadges({ toolCalls }: { toolCalls: Array<{ tool: string; summary: string }> }) {
  return (
    <div className="flex flex-wrap gap-1 mt-1">
      {toolCalls.map((tc, i) => (
        <span
          key={i}
          className="text-xs bg-secondary text-muted-foreground px-1.5 py-0.5 rounded"
          title={tc.summary}
        >
          {tc.tool}
        </span>
      ))}
    </div>
  );
}

function EventCard({ event, onSkillUpdateClick }: { event: SimEvent; onSkillUpdateClick?: (v: number) => void }) {
  const [expanded, setExpanded] = useState(false);
  const p = event.payload;
  const type = event.event_type;

  if (type === "heartbeat" || type === "stream_end") return null;

  if (type === "simulation_started") {
    return (
      <div className="border border-border rounded p-2 bg-secondary/30 text-xs text-muted-foreground">
        Simulation started — {String(p.symbol)} {String(p.timeframe)} {String(p.start_date)} → {String(p.end_date)} ({Number(p.total_bars).toLocaleString()} bars)
      </div>
    );
  }

  if (type === "signal_generated") {
    const dir = String(p.direction).toUpperCase();
    return (
      <div className="border border-yellow-500/40 rounded p-2 bg-yellow-500/5 text-xs">
        <span className="text-yellow-400 font-semibold">Signal: {dir}</span>
        <span className="text-muted-foreground ml-2">@ {formatPrice(p.price as number)}</span>
        <span className="text-muted-foreground ml-2">{String(p.bar_time ?? "").slice(0, 16)}</span>
      </div>
    );
  }

  if (type === "agent_thinking") {
    return (
      <div className="border border-border rounded p-2 bg-secondary/20 text-xs text-muted-foreground flex items-center gap-2">
        <span className="inline-block w-2 h-2 rounded-full bg-blue-400 animate-pulse" />
        {String(p.message ?? "Thinking...")}
      </div>
    );
  }

  if (type === "agent_thinking_done") {
    const tcs = (p.tool_calls as Array<{ tool: string; summary: string }>) || [];
    return (
      <div className="border border-border rounded p-2 bg-secondary/10 text-xs text-muted-foreground">
        <ToolCallBadges toolCalls={tcs} />
      </div>
    );
  }

  if (type === "agent_decision") {
    const action = String(p.action);
    const reasoning = String(p.reasoning ?? "");
    const isPlace = action === "place";
    return (
      <div className={`border rounded p-2 text-xs ${isPlace ? "border-green-500/40 bg-green-500/5" : "border-border bg-secondary/10"}`}>
        <div className="flex items-center gap-2 font-semibold">
          <span>{isPlace ? "Place" : "Skip"}</span>
          {isPlace && (
            <>
              <span className="uppercase text-green-400">{String(p.direction)}</span>
              <span className="text-muted-foreground font-normal">confidence: {String(p.confidence)}/10</span>
              {p.stop_loss && <span className="text-muted-foreground font-normal">SL: {formatPrice(p.stop_loss as number)}</span>}
            </>
          )}
        </div>
        {reasoning && (
          <div className="mt-1 text-muted-foreground">
            {expanded ? reasoning : reasoning.slice(0, 120)}
            {reasoning.length > 120 && (
              <button onClick={() => setExpanded(!expanded)} className="text-blue-400 ml-1 hover:underline">
                {expanded ? "less" : "more"}
              </button>
            )}
          </div>
        )}
      </div>
    );
  }

  if (type === "trade_opened") {
    const t = p.trade as Record<string, unknown>;
    return (
      <div className="border border-green-500/50 rounded p-2 bg-green-500/10 text-xs">
        <span className="text-green-400 font-semibold">Trade Opened</span>
        <span className="text-muted-foreground ml-2">{String(t?.direction ?? "").toUpperCase()}</span>
        <span className="text-muted-foreground ml-2">@ {formatPrice(t?.entry_price as number)}</span>
        <span className="text-muted-foreground ml-2">SL: {formatPrice(t?.stop_loss as number)}</span>
        {t?.take_profit != null && <span className="text-muted-foreground ml-2">TP: {formatPrice(t.take_profit as number)}</span>}
      </div>
    );
  }

  if (type === "hourly_check") {
    if (p.manual_close) {
      return (
        <div className="border border-orange-500/40 rounded p-2 bg-orange-500/5 text-xs">
          <span className="text-orange-400">Manual Close</span>
          <span className="text-muted-foreground ml-2">{String(p.reasoning ?? "").slice(0, 80)}</span>
        </div>
      );
    }
    if (!p.adjusted) return null; // Skip non-adjusting hourly checks to reduce noise
    return (
      <div className="border border-border rounded p-2 bg-secondary/10 text-xs text-muted-foreground">
        Hourly check — no adjustments needed
      </div>
    );
  }

  if (type === "sl_tp_adjusted") {
    return (
      <div className="border border-orange-500/40 rounded p-2 bg-orange-500/5 text-xs">
        <span className="text-orange-400 font-semibold">SL/TP Adjusted</span>
        {p.new_sl != null && <span className="text-muted-foreground ml-2">SL → {formatPrice(p.new_sl as number)}</span>}
        {p.new_tp != null && <span className="text-muted-foreground ml-2">TP → {formatPrice(p.new_tp as number)}</span>}
        <div className="text-muted-foreground mt-1">{String(p.reasoning ?? "").slice(0, 100)}</div>
      </div>
    );
  }

  if (type === "trade_closed") {
    const t = p.trade as Record<string, unknown>;
    const pnlPct = t?.pnl_pct as number ?? 0;
    const isWin = pnlPct > 0;
    return (
      <div className={`border rounded p-2 text-xs font-semibold ${isWin ? "border-green-500/50 bg-green-500/10 text-green-400" : "border-red-500/50 bg-red-500/10 text-red-400"}`}>
        Trade Closed — {isWin ? "WIN" : "LOSS"}
        <span className="ml-2">{pnlPct >= 0 ? "+" : ""}{pnlPct.toFixed(2)}%</span>
        <span className="ml-2 text-muted-foreground font-normal">{String(t?.exit_reason ?? "")}</span>
        <span className="ml-2 text-muted-foreground font-normal">@ {formatPrice(t?.exit_price as number)}</span>
      </div>
    );
  }

  if (type === "skill_updated") {
    const version = p.version as number;
    return (
      <div className="border border-purple-500/40 rounded p-2 bg-purple-500/5 text-xs">
        <span className="text-purple-400 font-semibold">Skill Updated → v{version}</span>
        <span className="text-muted-foreground ml-2">{String(p.reason ?? "").slice(0, 80)}</span>
        {onSkillUpdateClick && (
          <button
            onClick={() => onSkillUpdateClick(version)}
            className="ml-2 text-blue-400 hover:underline"
          >
            View
          </button>
        )}
      </div>
    );
  }

  if (type === "outcome_analysis") {
    const summary = String(p.summary ?? "");
    return (
      <div className="border border-blue-500/40 rounded p-2 bg-blue-500/5 text-xs">
        <span className="text-blue-400 font-semibold">Analysis:</span>
        <span className="text-muted-foreground ml-2">
          {expanded ? summary : summary.slice(0, 150)}
          {summary.length > 150 && (
            <button onClick={() => setExpanded(!expanded)} className="text-blue-400 ml-1 hover:underline">
              {expanded ? "less" : "more"}
            </button>
          )}
        </span>
      </div>
    );
  }

  if (type === "simulation_complete") {
    return (
      <div className="border border-green-500/60 rounded p-3 bg-green-500/10 text-xs">
        <div className="text-green-400 font-bold text-sm mb-2">Simulation Complete</div>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-muted-foreground">
          <span>Trades: <strong className="text-foreground">{String(p.total_trades ?? 0)}</strong></span>
          <span>Win Rate: <strong className="text-foreground">{(p.win_rate_pct as number ?? 0).toFixed(1)}%</strong></span>
          <span>Return: <strong className={`${(p.total_return_pct as number ?? 0) >= 0 ? "text-green-400" : "text-red-400"}`}>{(p.total_return_pct as number ?? 0) >= 0 ? "+" : ""}{(p.total_return_pct as number ?? 0).toFixed(2)}%</strong></span>
          <span>Profit Factor: <strong className="text-foreground">{(p.profit_factor as number ?? 0).toFixed(2)}</strong></span>
          <span>Signals: <strong className="text-foreground">{String(p.total_signals ?? 0)}</strong></span>
          <span>Skipped: <strong className="text-foreground">{String(p.skipped_signals ?? 0)}</strong></span>
        </div>
      </div>
    );
  }

  if (type === "simulation_error") {
    return (
      <div className="border border-red-500/50 rounded p-2 bg-red-500/10 text-xs text-red-400">
        Error: {String(p.message ?? "Unknown error")}
      </div>
    );
  }

  return null;
}

export function EventFeed({ events, onSkillUpdateClick }: EventFeedProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events.length]);

  if (events.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center text-muted-foreground text-sm">
        Events will appear here once the simulation starts.
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-3 space-y-1.5 text-xs">
      {events.map((ev, i) => (
        <EventCard key={i} event={ev} onSkillUpdateClick={onSkillUpdateClick} />
      ))}
      <div ref={bottomRef} />
    </div>
  );
}
