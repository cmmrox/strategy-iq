"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import { Play, Loader2, Settings2 } from "lucide-react";
import type { BacktestConfig } from "@/lib/types";

const TIMEFRAMES = ["1m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "12h", "1d"];
const EXCHANGES = ["binance", "bybit", "okx"];

interface BacktestConfigProps {
  sessionId: string;
  hasStrategy: boolean;
  onRun: (config: BacktestConfig) => Promise<void>;
  isRunning?: boolean;
}

export function BacktestConfigPanel({
  sessionId,
  hasStrategy,
  onRun,
  isRunning = false,
}: BacktestConfigProps) {
  const [symbol, setSymbol] = useState("BTCUSDT");
  const [exchange, setExchange] = useState("binance");
  const [selectedTfs, setSelectedTfs] = useState<string[]>(["1h", "4h"]);
  const [startDate, setStartDate] = useState("2024-01-01");
  const [endDate, setEndDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [capital, setCapital] = useState("10000");
  const [commission, setCommission] = useState("0.1");
  const [slippage, setSlippage] = useState("0.05");

  const toggleTf = (tf: string) => {
    setSelectedTfs((prev) =>
      prev.includes(tf) ? prev.filter((t) => t !== tf) : [...prev, tf]
    );
  };

  const handleRun = async () => {
    if (!hasStrategy) return;
    await onRun({
      session_id: sessionId,
      symbol: symbol.toUpperCase(),
      exchange,
      timeframes: selectedTfs,
      start_date: startDate,
      end_date: endDate,
      initial_capital: parseFloat(capital) || 10000,
      commission: parseFloat(commission) / 100 || 0.001,
      slippage: parseFloat(slippage) / 100 || 0.0005,
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Settings2 className="w-4 h-4 text-primary" />
        <h3 className="text-sm font-semibold text-foreground">Backtest Configuration</h3>
      </div>

      {!hasStrategy && (
        <div className="bg-secondary/50 rounded-lg p-3 text-xs text-muted-foreground">
          ⚠ Analyze a Pine Script strategy in the Workspace tab first.
        </div>
      )}

      {/* Symbol + Exchange */}
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">Symbol</Label>
          <Input
            value={symbol}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            placeholder="BTCUSDT"
            className="h-8 text-sm font-mono bg-secondary border-border"
          />
        </div>
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">Exchange</Label>
          <Select value={exchange} onValueChange={(v) => v && setExchange(v)}>
            <SelectTrigger className="h-8 text-sm bg-secondary border-border">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {EXCHANGES.map((ex) => (
                <SelectItem key={ex} value={ex} className="capitalize">
                  {ex.charAt(0).toUpperCase() + ex.slice(1)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Timeframes */}
      <div className="space-y-1.5">
        <Label className="text-xs text-muted-foreground">
          Timeframes{" "}
          <span className="text-muted-foreground/60">({selectedTfs.length} selected)</span>
        </Label>
        <div className="flex flex-wrap gap-1.5">
          {TIMEFRAMES.map((tf) => (
            <button
              key={tf}
              onClick={() => toggleTf(tf)}
              className={cn(
                "px-2.5 py-1 rounded text-xs font-medium transition-colors",
                selectedTfs.includes(tf)
                  ? "bg-primary text-primary-foreground"
                  : "bg-secondary text-muted-foreground hover:text-foreground border border-border"
              )}
            >
              {tf}
            </button>
          ))}
        </div>
      </div>

      {/* Date Range */}
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">Start Date</Label>
          <Input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="h-8 text-sm bg-secondary border-border"
          />
        </div>
        <div className="space-y-1.5">
          <Label className="text-xs text-muted-foreground">End Date</Label>
          <Input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="h-8 text-sm bg-secondary border-border"
          />
        </div>
      </div>

      <Separator className="bg-border" />

      {/* Capital & Fees */}
      <div className="space-y-3">
        <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
          Capital & Fees
        </p>
        <div className="grid grid-cols-3 gap-3">
          <div className="space-y-1.5">
            <Label className="text-xs text-muted-foreground">Initial Capital ($)</Label>
            <Input
              type="number"
              value={capital}
              onChange={(e) => setCapital(e.target.value)}
              min="100"
              step="1000"
              className="h-8 text-sm font-mono bg-secondary border-border"
            />
          </div>
          <div className="space-y-1.5">
            <Label className="text-xs text-muted-foreground">Commission (%)</Label>
            <Input
              type="number"
              value={commission}
              onChange={(e) => setCommission(e.target.value)}
              min="0"
              max="5"
              step="0.01"
              className="h-8 text-sm font-mono bg-secondary border-border"
            />
          </div>
          <div className="space-y-1.5">
            <Label className="text-xs text-muted-foreground">Slippage (%)</Label>
            <Input
              type="number"
              value={slippage}
              onChange={(e) => setSlippage(e.target.value)}
              min="0"
              max="2"
              step="0.01"
              className="h-8 text-sm font-mono bg-secondary border-border"
            />
          </div>
        </div>
      </div>

      {/* Run Button */}
      <Button
        onClick={handleRun}
        disabled={!hasStrategy || isRunning || selectedTfs.length === 0}
        className="w-full gap-2"
        size="default"
      >
        {isRunning ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Running Backtest...
          </>
        ) : (
          <>
            <Play className="w-4 h-4" />
            Run Backtest
          </>
        )}
      </Button>

      {selectedTfs.length === 0 && (
        <p className="text-xs text-loss text-center">Select at least one timeframe</p>
      )}
    </div>
  );
}
