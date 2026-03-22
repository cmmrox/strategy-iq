"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";
import { ScrollArea } from "@/components/ui/scroll-area";
import { EquityCurve, MonthlyPnlChart } from "@/components/EquityCurve";
import { TradeTable } from "@/components/TradeTable";
import { TradeChart } from "@/components/TradeChart";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, Bot, BarChart3, List, CandlestickChart } from "lucide-react";
import type { BacktestResponse, TimeframeResult, BacktestStats } from "@/lib/types";

interface ResultsDashboardProps {
  results: BacktestResponse;
}

function StatCard({
  label,
  value,
  positive,
  format = "text",
}: {
  label: string;
  value: number | string;
  positive?: boolean;
  format?: "text" | "currency" | "percent" | "number";
}) {
  let displayValue: string;
  const v = typeof value === "number" ? value : parseFloat(String(value));

  if (format === "currency") {
    displayValue =
      (v >= 0 ? "" : "-") +
      "$" +
      Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  } else if (format === "percent") {
    displayValue = (v >= 0 ? "+" : "") + v.toFixed(2) + "%";
  } else if (format === "number") {
    displayValue = v.toLocaleString("en-US", { maximumFractionDigits: 2 });
  } else {
    displayValue = String(value);
  }

  const colorClass =
    positive === undefined
      ? "text-foreground"
      : positive
      ? "text-profit"
      : "text-loss";

  return (
    <div className="bg-secondary/50 rounded-lg p-3 space-y-1">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={cn("text-base font-semibold font-mono", colorClass)}>
        {displayValue}
      </p>
    </div>
  );
}

function StatsGrid({ stats }: { stats: BacktestStats }) {
  const isProfit = stats.total_return_pct >= 0;

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
      <StatCard
        label="Total Return"
        value={stats.total_return_pct}
        positive={isProfit}
        format="percent"
      />
      <StatCard
        label="Total P&L"
        value={stats.total_pnl_usdt}
        positive={stats.total_pnl_usdt >= 0}
        format="currency"
      />
      <StatCard
        label="Total Trades"
        value={stats.total_trades}
        format="number"
      />
      <StatCard
        label="Win Rate"
        value={stats.win_rate_pct}
        positive={stats.win_rate_pct >= 50}
        format="percent"
      />
      <StatCard
        label="Wins / Losses"
        value={`${stats.winning_trades} / ${stats.losing_trades}`}
      />
      <StatCard
        label="Profit Factor"
        value={stats.profit_factor}
        positive={stats.profit_factor >= 1.5}
        format="number"
      />
      <StatCard
        label="Max Drawdown"
        value={-Math.abs(stats.max_drawdown_pct)}
        positive={false}
        format="percent"
      />
      <StatCard
        label="Sharpe Ratio"
        value={stats.sharpe_ratio}
        positive={stats.sharpe_ratio >= 1}
        format="number"
      />
      <StatCard
        label="Avg Win"
        value={stats.avg_win_usdt}
        positive={true}
        format="currency"
      />
      <StatCard
        label="Avg Loss"
        value={-Math.abs(stats.avg_loss_usdt)}
        positive={false}
        format="currency"
      />
      <StatCard
        label="Expectancy"
        value={stats.expectancy_usdt}
        positive={stats.expectancy_usdt >= 0}
        format="currency"
      />
      <StatCard
        label="Best Trade"
        value={stats.best_trade_usdt}
        positive={true}
        format="currency"
      />
      <StatCard
        label="Worst Trade"
        value={stats.worst_trade_usdt}
        positive={false}
        format="currency"
      />
      <StatCard
        label="Final Value"
        value={stats.final_value_usdt}
        format="currency"
      />
    </div>
  );
}

function MultiTFComparison({
  results,
}: {
  results: Record<string, TimeframeResult>;
}) {
  const tfs = Object.keys(results).filter((tf) => !results[tf].error);
  if (tfs.length < 2) return null;

  const metrics: Array<{ key: keyof BacktestStats; label: string; format: string }> = [
    { key: "total_return_pct", label: "Return %", format: "percent" },
    { key: "win_rate_pct", label: "Win Rate", format: "percent" },
    { key: "total_trades", label: "Trades", format: "number" },
    { key: "profit_factor", label: "Profit Factor", format: "number" },
    { key: "max_drawdown_pct", label: "Max DD", format: "percent" },
    { key: "sharpe_ratio", label: "Sharpe", format: "number" },
    { key: "expectancy_usdt", label: "Expectancy", format: "currency" },
  ];

  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-border">
            <th className="text-left p-3 text-muted-foreground font-medium">Metric</th>
            {tfs.map((tf) => (
              <th key={tf} className="text-right p-3 text-muted-foreground font-medium">
                {tf.toUpperCase()}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => (
            <tr key={m.key} className="border-b border-border/50 hover:bg-secondary/30">
              <td className="p-3 text-muted-foreground">{m.label}</td>
              {tfs.map((tf) => {
                const v = results[tf]?.stats?.[m.key] ?? 0;
                const n = typeof v === "number" ? v : 0;
                let display = "";
                if (m.format === "percent") display = (n >= 0 ? "+" : "") + n.toFixed(2) + "%";
                else if (m.format === "currency") display = (n >= 0 ? "" : "-") + "$" + Math.abs(n).toFixed(2);
                else display = n.toFixed(2);

                const isGood = m.key === "max_drawdown_pct" ? n >= 0 : n >= 0;
                return (
                  <td
                    key={tf}
                    className={cn(
                      "p-3 text-right font-mono",
                      m.key === "max_drawdown_pct"
                        ? "text-loss"
                        : n >= 0
                        ? "text-profit"
                        : "text-loss"
                    )}
                  >
                    {display}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ResultsDashboard({ results }: ResultsDashboardProps) {
  const timeframes = Object.keys(results.results);
  const [selectedTf, setSelectedTf] = useState(timeframes[0] || "");

  if (!timeframes.length) {
    return (
      <div className="text-center py-8 text-muted-foreground text-sm">
        No results to display
      </div>
    );
  }

  const currentResult = results.results[selectedTf];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-lg font-semibold text-foreground">
            Backtest Results — {results.symbol}
          </h2>
          <p className="text-sm text-muted-foreground">Run #{results.run_id}</p>
        </div>
        <div className="flex gap-2 flex-wrap">
          {timeframes.map((tf) => (
            <button
              key={tf}
              onClick={() => setSelectedTf(tf)}
              className={cn(
                "px-3 py-1 rounded-full text-xs font-medium transition-colors",
                selectedTf === tf
                  ? "bg-primary text-primary-foreground"
                  : "bg-secondary text-muted-foreground hover:text-foreground"
              )}
            >
              {tf.toUpperCase()}
              {results.results[tf]?.error && (
                <span className="ml-1 text-loss">✗</span>
              )}
            </button>
          ))}
        </div>
      </div>

      {currentResult?.error ? (
        <Card className="border-loss/30">
          <CardContent className="pt-6">
            <p className="text-loss text-sm">
              ⚠ Backtest failed for {selectedTf}: {currentResult.error}
            </p>
          </CardContent>
        </Card>
      ) : (
        <Tabs defaultValue="stats">
          <TabsList className="bg-secondary">
            <TabsTrigger value="stats" className="text-xs gap-1">
              <BarChart3 className="w-3 h-3" />Statistics
            </TabsTrigger>
            <TabsTrigger value="charts" className="text-xs gap-1">
              <TrendingUp className="w-3 h-3" />Charts
            </TabsTrigger>
            <TabsTrigger value="tradechart" className="text-xs gap-1">
              <CandlestickChart className="w-3 h-3" />Trade Chart
            </TabsTrigger>
            <TabsTrigger value="trades" className="text-xs gap-1">
              <List className="w-3 h-3" />
              Trades ({currentResult?.trades?.length ?? 0})
            </TabsTrigger>
            {timeframes.length > 1 && (
              <TabsTrigger value="comparison" className="text-xs gap-1">
                Compare
              </TabsTrigger>
            )}
          </TabsList>

          {/* Stats tab */}
          <TabsContent value="stats" className="mt-4 space-y-4">
            {currentResult?.stats && <StatsGrid stats={currentResult.stats} />}
          </TabsContent>

          {/* Charts tab */}
          <TabsContent value="charts" className="mt-4 space-y-6">
            <Card className="border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-primary" />
                  Equity Curve
                </CardTitle>
              </CardHeader>
              <CardContent>
                <EquityCurve
                  data={currentResult?.equity_curve ?? []}
                  initialCapital={results.results[selectedTf]?.stats?.initial_capital ?? 10000}
                />
              </CardContent>
            </Card>

            <Card className="border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-primary" />
                  Monthly P&L
                </CardTitle>
              </CardHeader>
              <CardContent>
                <MonthlyPnlChart data={currentResult?.monthly_pnl ?? []} />
              </CardContent>
            </Card>
          </TabsContent>

          {/* Trade Chart tab */}
          <TabsContent value="tradechart" className="mt-4">
            <Card className="border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-medium flex items-center gap-2">
                  <CandlestickChart className="w-4 h-4 text-primary" />
                  Trade Chart — {results.symbol} {selectedTf.toUpperCase()}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <TradeChart
                  candles={currentResult?.candles ?? []}
                  trades={currentResult?.trades ?? []}
                />
              </CardContent>
            </Card>
          </TabsContent>

          {/* Trades tab */}
          <TabsContent value="trades" className="mt-4">
            <TradeTable trades={currentResult?.trades ?? []} />
          </TabsContent>

          {/* Comparison tab */}
          {timeframes.length > 1 && (
            <TabsContent value="comparison" className="mt-4">
              <MultiTFComparison results={results.results} />
            </TabsContent>
          )}
        </Tabs>
      )}

      {/* AI Analysis */}
      {results.ai_analysis && (
        <Card className="border-primary/20 bg-primary/5">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center gap-2">
              <Bot className="w-4 h-4 text-primary" />
              AI Analysis
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-foreground leading-relaxed">{results.ai_analysis}</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
