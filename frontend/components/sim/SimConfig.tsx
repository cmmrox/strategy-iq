"use client";

import { useState } from "react";
import { Play, Trash2 } from "lucide-react";
import type { SimRunStatus } from "@/lib/sim-api";
import { deleteSimulationRun } from "@/lib/sim-api";

interface SimConfigProps {
  sessionId: string;
  onRun: (config: {
    symbol: string;
    exchange: string;
    timeframe: string;
    start_date: string;
    end_date: string;
    initial_capital: number;
  }) => void;
  isRunning: boolean;
  pastRuns: SimRunStatus[];
  onRunSelect?: (run: SimRunStatus) => void;
  onRunsRefresh?: () => void;
}

export function SimConfig({
  sessionId,
  onRun,
  isRunning,
  pastRuns,
  onRunSelect,
  onRunsRefresh,
}: SimConfigProps) {
  const [symbol, setSymbol] = useState("BTCUSDT");
  const [exchange, setExchange] = useState("binance");
  const [timeframe, setTimeframe] = useState("1h");
  const [startDate, setStartDate] = useState("2024-01-01");
  const [endDate, setEndDate] = useState("2024-06-30");
  const [capital, setCapital] = useState(10000);

  async function handleDelete(runId: number, e: React.MouseEvent) {
    e.stopPropagation();
    try {
      await deleteSimulationRun(runId);
      onRunsRefresh?.();
    } catch {}
  }

  const statusColors: Record<string, string> = {
    pending: "text-muted-foreground",
    running: "text-yellow-400",
    complete: "text-green-400",
    failed: "text-red-400",
  };

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex-shrink-0 p-3 border-b border-border">
        <h2 className="text-xs font-semibold text-foreground mb-3">Agent Simulation Config</h2>

        <div className="space-y-2">
          <div>
            <label className="text-xs text-muted-foreground">Symbol</label>
            <input
              type="text"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value.toUpperCase())}
              className="w-full mt-0.5 text-xs bg-background border border-border rounded px-2 py-1.5 text-foreground"
              placeholder="BTCUSDT"
            />
          </div>

          <div>
            <label className="text-xs text-muted-foreground">Exchange</label>
            <select
              value={exchange}
              onChange={(e) => setExchange(e.target.value)}
              className="w-full mt-0.5 text-xs bg-background border border-border rounded px-2 py-1.5 text-foreground"
            >
              <option value="binance">Binance</option>
              <option value="bybit">Bybit</option>
              <option value="okx">OKX</option>
            </select>
          </div>

          <div>
            <label className="text-xs text-muted-foreground">Timeframe</label>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
              className="w-full mt-0.5 text-xs bg-background border border-border rounded px-2 py-1.5 text-foreground"
            >
              <option value="15m">15m</option>
              <option value="1h">1h</option>
              <option value="4h">4h</option>
              <option value="1d">1d</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs text-muted-foreground">Start Date</label>
              <input
                type="text"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                placeholder="YYYY-MM-DD"
                className="w-full mt-0.5 text-xs bg-background border border-border rounded px-2 py-1.5 text-foreground"
              />
            </div>
            <div>
              <label className="text-xs text-muted-foreground">End Date</label>
              <input
                type="text"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                placeholder="YYYY-MM-DD"
                className="w-full mt-0.5 text-xs bg-background border border-border rounded px-2 py-1.5 text-foreground"
              />
            </div>
          </div>

          <div>
            <label className="text-xs text-muted-foreground">Initial Capital ($)</label>
            <input
              type="number"
              value={capital}
              onChange={(e) => setCapital(Number(e.target.value))}
              className="w-full mt-0.5 text-xs bg-background border border-border rounded px-2 py-1.5 text-foreground"
              min={100}
            />
          </div>
        </div>

        <div className="mt-2 p-2 bg-yellow-500/10 border border-yellow-500/30 rounded text-xs text-yellow-400">
          Agent Sim uses Claude API — each simulation makes multiple AI calls per signal.
        </div>

        <button
          onClick={() => onRun({ symbol, exchange, timeframe, start_date: startDate, end_date: endDate, initial_capital: capital })}
          disabled={isRunning || !sessionId}
          className="mt-3 w-full flex items-center justify-center gap-2 px-3 py-2 bg-primary text-primary-foreground rounded text-xs font-semibold disabled:opacity-50 hover:bg-primary/90 transition-colors"
        >
          <Play className="w-3 h-3" />
          {isRunning ? "Running..." : "Run Simulation"}
        </button>

        {!sessionId && (
          <p className="text-xs text-red-400 mt-1 text-center">Analyze a strategy first in Workspace</p>
        )}
      </div>

      {/* Past runs */}
      <div className="flex-1 overflow-y-auto p-3">
        <h3 className="text-xs font-semibold text-muted-foreground mb-2">Past Runs</h3>
        {pastRuns.length === 0 ? (
          <p className="text-xs text-muted-foreground">No runs yet.</p>
        ) : (
          <div className="space-y-1">
            {pastRuns.map((run) => (
              <div
                key={run.id}
                onClick={() => onRunSelect?.(run)}
                className="border border-border rounded p-2 cursor-pointer hover:bg-secondary/30 transition-colors text-xs group"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-foreground">
                    #{run.id} {run.symbol} {run.timeframe}
                  </span>
                  <div className="flex items-center gap-1">
                    <span className={`capitalize ${statusColors[run.status] ?? "text-muted-foreground"}`}>
                      {run.status}
                    </span>
                    <button
                      onClick={(e) => handleDelete(run.id, e)}
                      className="opacity-0 group-hover:opacity-100 text-muted-foreground hover:text-red-400 ml-1"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
                <div className="text-muted-foreground mt-0.5">
                  {run.start_date} → {run.end_date}
                </div>
                {run.status === "complete" && (
                  <div className="flex gap-2 mt-0.5">
                    <span className={run.total_return_pct >= 0 ? "text-green-400" : "text-red-400"}>
                      {run.total_return_pct >= 0 ? "+" : ""}{run.total_return_pct.toFixed(2)}%
                    </span>
                    <span className="text-muted-foreground">{run.total_trades} trades</span>
                    <span className="text-muted-foreground">{run.win_rate_pct.toFixed(0)}% win</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
