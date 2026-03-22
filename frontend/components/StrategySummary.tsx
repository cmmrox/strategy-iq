"use client";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Copy, Code2, RefreshCw } from "lucide-react";
import type { StrategySummary as StrategySummaryType } from "@/lib/types";
import { useState } from "react";

interface StrategySummaryProps {
  summary?: StrategySummaryType | null;
  pythonCode?: string | null;
  pineScript?: string | null;
  strategyName?: string;
  onRegeneratePine?: () => Promise<void>;
}

export function StrategySummaryPanel({
  summary,
  pythonCode,
  pineScript,
  strategyName,
  onRegeneratePine,
}: StrategySummaryProps) {
  const [activeTab, setActiveTab] = useState<"summary" | "python" | "pine">("summary");
  const [copied, setCopied] = useState<string | null>(null);

  const copyToClipboard = async (text: string, key: string) => {
    await navigator.clipboard.writeText(text);
    setCopied(key);
    setTimeout(() => setCopied(null), 2000);
  };

  if (!summary && !pythonCode) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-center px-6">
        <Code2 className="w-12 h-12 text-muted-foreground mb-3 opacity-40" />
        <p className="text-sm font-medium text-muted-foreground">No strategy loaded</p>
        <p className="text-xs text-muted-foreground mt-1">
          Paste Pine Script and click &quot;Analyze Code&quot; to get started
        </p>
      </div>
    );
  }

  const tabs = [
    { id: "summary" as const, label: "Summary" },
    { id: "python" as const, label: "Python" },
    { id: "pine" as const, label: "Pine Script" },
  ];

  return (
    <div className="h-full flex flex-col">
      {/* Tab bar */}
      <div className="flex border-b border-border px-3 pt-2">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-3 py-2 text-xs font-medium border-b-2 transition-colors ${
              activeTab === tab.id
                ? "border-primary text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Content */}
      <ScrollArea className="flex-1">
        <div className="p-4 space-y-4">
          {activeTab === "summary" && summary && (
            <>
              {/* Strategy name */}
              <div>
                <h3 className="text-sm font-semibold text-foreground">{strategyName || summary.name}</h3>
                <p className="text-xs text-muted-foreground mt-0.5">{summary.name}</p>
              </div>

              {/* Pillars */}
              {summary.pillars && summary.pillars.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">
                    Strategy Pillars
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {summary.pillars.map((p, i) => (
                      <Badge key={i} variant="secondary" className="text-xs">
                        {p}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {/* Parameters */}
              {summary.parameters && Object.keys(summary.parameters).length > 0 && (
                <div>
                  <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">
                    Parameters
                  </p>
                  <div className="space-y-1">
                    {Object.entries(summary.parameters).map(([key, val]) => (
                      <div key={key} className="flex items-center justify-between text-xs">
                        <span className="text-muted-foreground font-mono">{key}</span>
                        <span className="text-foreground font-mono bg-secondary px-2 py-0.5 rounded">
                          {String(val)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}

          {activeTab === "python" && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Python Code
                </p>
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-6 text-xs gap-1"
                  onClick={() => copyToClipboard(pythonCode || "", "python")}
                >
                  <Copy className="w-3 h-3" />
                  {copied === "python" ? "Copied!" : "Copy"}
                </Button>
              </div>
              <pre className="text-xs font-mono bg-[#1e1e1e] text-[#d4d4d4] p-4 rounded-lg overflow-x-auto whitespace-pre-wrap leading-relaxed">
                {pythonCode || "No Python code yet"}
              </pre>
            </div>
          )}

          {activeTab === "pine" && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Pine Script
                </p>
                <div className="flex gap-1">
                  {onRegeneratePine && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-6 text-xs gap-1"
                      onClick={onRegeneratePine}
                    >
                      <RefreshCw className="w-3 h-3" />
                      Regenerate
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 text-xs gap-1"
                    onClick={() => copyToClipboard(pineScript || "", "pine")}
                  >
                    <Copy className="w-3 h-3" />
                    {copied === "pine" ? "Copied!" : "Copy"}
                  </Button>
                </div>
              </div>
              <pre className="text-xs font-mono bg-[#1e1e1e] text-[#d4d4d4] p-4 rounded-lg overflow-x-auto whitespace-pre-wrap leading-relaxed">
                {pineScript || "No Pine Script yet"}
              </pre>
            </div>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}
