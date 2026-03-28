"use client";

interface AgentStatsProps {
  totalSignals: number;
  placed: number;
  skipped: number;
  winRate: number;
  returnPct: number;
  skillUpdates: number;
  status: string;
}

export function AgentStats({
  totalSignals,
  placed,
  skipped,
  winRate,
  returnPct,
  skillUpdates,
  status,
}: AgentStatsProps) {
  const statusColor =
    status === "running"
      ? "text-yellow-400"
      : status === "complete"
      ? "text-green-400"
      : status === "failed"
      ? "text-red-400"
      : "text-muted-foreground";

  return (
    <div className="border-t border-border bg-card px-4 py-2 flex items-center gap-6 text-sm flex-wrap">
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Status:</span>
        <span className={`font-medium capitalize ${statusColor}`}>{status || "idle"}</span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Signals:</span>
        <span className="font-medium text-foreground">{totalSignals}</span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Placed:</span>
        <span className="font-medium text-green-400">{placed}</span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Skipped:</span>
        <span className="font-medium text-muted-foreground">{skipped}</span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Win%:</span>
        <span className={`font-medium ${winRate >= 50 ? "text-green-400" : "text-red-400"}`}>
          {winRate.toFixed(1)}%
        </span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Return:</span>
        <span className={`font-medium ${returnPct >= 0 ? "text-green-400" : "text-red-400"}`}>
          {returnPct >= 0 ? "+" : ""}
          {returnPct.toFixed(2)}%
        </span>
      </div>
      <div className="flex items-center gap-1.5">
        <span className="text-muted-foreground">Skill Updates:</span>
        <span className="font-medium text-purple-400">{skillUpdates}</span>
      </div>
    </div>
  );
}
