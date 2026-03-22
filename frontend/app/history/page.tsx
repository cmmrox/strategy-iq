"use client";

import { useEffect, useState } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ResultsDashboard } from "@/components/ResultsDashboard";
import { listHistory, getHistoryRun, deleteHistoryRun } from "@/lib/api";
import type { HistoryRunSummary, HistoryRunDetail } from "@/lib/types";
import { cn } from "@/lib/utils";
import {
  History,
  Trash2,
  Eye,
  ArrowLeft,
  TrendingUp,
  TrendingDown,
  Calendar,
  Loader2,
  RefreshCw,
} from "lucide-react";

function RunCard({
  run,
  onView,
  onDelete,
}: {
  run: HistoryRunSummary;
  onView: () => void;
  onDelete: () => void;
}) {
  const stats = run.summary_stats;
  const returnPct = stats?.total_return_pct ?? 0;
  const isProfit = returnPct >= 0;

  return (
    <div className="border border-border rounded-lg p-4 hover:border-primary/40 hover:bg-secondary/20 transition-all group">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className="text-sm font-semibold text-foreground truncate">
              {run.strategy_name || "Unnamed Strategy"}
            </h3>
            <Badge variant="secondary" className="text-xs font-mono">
              {run.symbol}
            </Badge>
            <Badge variant="outline" className="text-xs capitalize">
              {run.exchange}
            </Badge>
          </div>

          <div className="flex items-center gap-3 mt-2 text-xs text-muted-foreground flex-wrap">
            <span className="flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              {new Date(run.created_at).toLocaleDateString("en-US", {
                month: "short", day: "numeric", year: "numeric",
                hour: "2-digit", minute: "2-digit",
              })}
            </span>
            <span>{run.start_date} → {run.end_date}</span>
            <span>${run.initial_capital.toLocaleString()}</span>
          </div>

          {/* Timeframes */}
          <div className="flex gap-1 mt-2 flex-wrap">
            {(run.timeframes || []).map((tf) => (
              <span key={tf} className="text-xs bg-secondary px-1.5 py-0.5 rounded font-mono text-muted-foreground">
                {tf}
              </span>
            ))}
          </div>
        </div>

        {/* Stats */}
        <div className="flex flex-col items-end gap-1 flex-shrink-0">
          <div className={cn("text-lg font-bold font-mono", isProfit ? "text-profit" : "text-loss")}>
            {returnPct >= 0 ? "+" : ""}{returnPct.toFixed(2)}%
          </div>
          {stats?.total_trades !== undefined && (
            <div className="text-xs text-muted-foreground">
              {stats.total_trades} trades · {stats.win_rate_pct?.toFixed(1)}% WR
            </div>
          )}
          {stats?.profit_factor !== undefined && (
            <div className="text-xs text-muted-foreground">
              PF: {stats.profit_factor?.toFixed(2)}
            </div>
          )}
        </div>
      </div>

      {/* Actions */}
      <div className="flex gap-2 mt-3 pt-3 border-t border-border">
        <Button
          variant="secondary"
          size="sm"
          className="h-7 text-xs gap-1"
          onClick={onView}
        >
          <Eye className="w-3 h-3" />
          View Results
        </Button>
        <Button
          variant="ghost"
          size="sm"
          className="h-7 text-xs gap-1 text-muted-foreground hover:text-loss ml-auto"
          onClick={onDelete}
        >
          <Trash2 className="w-3 h-3" />
          Delete
        </Button>
      </div>
    </div>
  );
}

export default function HistoryPage() {
  const [runs, setRuns] = useState<HistoryRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedRun, setSelectedRun] = useState<HistoryRunDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listHistory({ limit: 100 });
      setRuns(data.runs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleView = async (run: HistoryRunSummary) => {
    setLoadingDetail(true);
    try {
      const detail = await getHistoryRun(run.id);
      setSelectedRun(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load run details");
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleDelete = async (runId: number) => {
    if (!confirm("Delete this backtest run?")) return;
    try {
      await deleteHistoryRun(runId);
      setRuns((prev) => prev.filter((r) => r.id !== runId));
      if (selectedRun?.id === runId) setSelectedRun(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete run");
    }
  };

  if (selectedRun) {
    return (
      <div className="h-screen flex flex-col overflow-hidden">
        {/* Top bar */}
        <div className="flex items-center gap-3 px-4 py-2 border-b border-border bg-card flex-shrink-0">
          <Button
            variant="ghost"
            size="sm"
            className="h-7 gap-1 text-xs"
            onClick={() => setSelectedRun(null)}
          >
            <ArrowLeft className="w-3 h-3" />
            Back to History
          </Button>
          <span className="text-muted-foreground">|</span>
          <span className="text-sm font-medium text-foreground">{selectedRun.strategy_name}</span>
          <Badge variant="secondary" className="text-xs font-mono">{selectedRun.symbol}</Badge>
        </div>
        <ScrollArea className="flex-1">
          <div className="p-6">
            <ResultsDashboard
              results={{
                run_id: selectedRun.id,
                session_id: selectedRun.session_id,
                symbol: selectedRun.symbol,
                timeframes: selectedRun.timeframes,
                results: selectedRun.results,
                ai_analysis: selectedRun.ai_analysis,
              }}
            />
          </div>
        </ScrollArea>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col overflow-hidden">
      {/* Top bar */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-border bg-card flex-shrink-0">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-primary" />
          <h2 className="text-sm font-semibold text-foreground">History</h2>
          <Badge variant="secondary" className="text-xs">{runs.length} runs</Badge>
        </div>
        <Button
          variant="ghost"
          size="sm"
          className="h-7 gap-1 text-xs"
          onClick={loadHistory}
          disabled={loading}
        >
          <RefreshCw className={cn("w-3 h-3", loading && "animate-spin")} />
          Refresh
        </Button>
      </div>

      <ScrollArea className="flex-1">
        <div className="p-4">
          {error && (
            <div className="mb-4 bg-loss/10 border border-loss/30 rounded-lg p-3 text-sm text-loss">
              {error}
            </div>
          )}

          {loading && (
            <div className="flex items-center justify-center h-40 gap-2 text-muted-foreground text-sm">
              <Loader2 className="w-4 h-4 animate-spin" />
              Loading history...
            </div>
          )}

          {loadingDetail && (
            <div className="fixed inset-0 bg-background/80 backdrop-blur flex items-center justify-center z-50">
              <div className="flex items-center gap-2 text-foreground bg-card border border-border rounded-lg px-4 py-3">
                <Loader2 className="w-4 h-4 animate-spin" />
                Loading results...
              </div>
            </div>
          )}

          {!loading && runs.length === 0 && (
            <div className="flex flex-col items-center justify-center h-60 text-center">
              <History className="w-12 h-12 text-muted-foreground opacity-30 mb-3" />
              <p className="text-sm font-medium text-muted-foreground">No backtest runs yet</p>
              <p className="text-xs text-muted-foreground mt-1">
                Run a backtest in the Backtest tab to see it here.
              </p>
            </div>
          )}

          {!loading && runs.length > 0 && (
            <div className="space-y-3">
              {runs.map((run) => (
                <RunCard
                  key={run.id}
                  run={run}
                  onView={() => handleView(run)}
                  onDelete={() => handleDelete(run.id)}
                />
              ))}
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
