"use client";

import { useEffect, useState, useRef } from "react";
import { BacktestConfigPanel } from "@/components/BacktestConfig";
import { ResultsDashboard } from "@/components/ResultsDashboard";
import { ScrollArea } from "@/components/ui/scroll-area";
import { getOrCreateSessionId } from "@/lib/session";
import { getSessionState, runBacktest } from "@/lib/api";
import type { BacktestConfig, BacktestResponse } from "@/lib/types";
import { TrendingUp, AlertCircle } from "lucide-react";

export default function BacktestPage() {
  const [sessionId, setSessionId] = useState<string>("");
  const [hasStrategy, setHasStrategy] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [results, setResults] = useState<BacktestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const initialized = useRef(false);

  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    const id = getOrCreateSessionId();
    setSessionId(id);

    getSessionState(id).then((state) => {
      setHasStrategy(!!state.python_code);
    }).catch(() => {});
  }, []);

  const handleRunBacktest = async (config: BacktestConfig) => {
    setIsRunning(true);
    setError(null);

    try {
      const result = await runBacktest(config);
      setResults(result);
      // Scroll to results
      setTimeout(() => {
        document.getElementById("results-section")?.scrollIntoView({ behavior: "smooth" });
      }, 100);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backtest failed");
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="h-screen flex flex-col overflow-hidden">
      {/* Top bar */}
      <div className="flex items-center gap-3 px-4 py-2 border-b border-border bg-card flex-shrink-0">
        <TrendingUp className="w-4 h-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Backtest</h2>
        {hasStrategy && (
          <span className="text-xs text-profit">● Strategy loaded</span>
        )}
        {!hasStrategy && (
          <span className="text-xs text-muted-foreground">
            Go to Workspace to analyze a strategy first
          </span>
        )}
      </div>

      <div className="flex-1 overflow-hidden flex">
        {/* Left: Config panel */}
        <div className="w-80 flex-shrink-0 border-r border-border overflow-y-auto">
          <div className="p-4">
            <BacktestConfigPanel
              sessionId={sessionId}
              hasStrategy={hasStrategy}
              onRun={handleRunBacktest}
              isRunning={isRunning}
            />
          </div>
        </div>

        {/* Right: Results */}
        <ScrollArea className="flex-1">
          <div className="p-6" id="results-section">
            {error && (
              <div className="mb-4 flex items-start gap-3 bg-loss/10 border border-loss/30 rounded-lg p-4">
                <AlertCircle className="w-4 h-4 text-loss flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-loss">Backtest Failed</p>
                  <p className="text-xs text-muted-foreground mt-1">{error}</p>
                </div>
              </div>
            )}

            {!results && !error && (
              <div className="flex flex-col items-center justify-center h-[60vh] text-center">
                <div className="w-16 h-16 bg-secondary rounded-full flex items-center justify-center mb-4">
                  <TrendingUp className="w-8 h-8 text-muted-foreground" />
                </div>
                <h3 className="text-sm font-medium text-foreground">No Results Yet</h3>
                <p className="text-xs text-muted-foreground mt-1 max-w-xs">
                  Configure your backtest parameters and click Run Backtest to see results here.
                </p>
              </div>
            )}

            {isRunning && (
              <div className="flex flex-col items-center justify-center h-[60vh] text-center">
                <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mb-4 animate-pulse">
                  <TrendingUp className="w-8 h-8 text-primary" />
                </div>
                <h3 className="text-sm font-medium text-foreground">Running Backtest...</h3>
                <p className="text-xs text-muted-foreground mt-1">
                  Fetching data and running simulation. This may take a moment.
                </p>
              </div>
            )}

            {results && !isRunning && (
              <ResultsDashboard results={results} />
            )}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
