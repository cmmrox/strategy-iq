"use client";

import { useState } from "react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { TradeRecord } from "@/lib/types";

interface TradeTableProps {
  trades: TradeRecord[];
}

type SortKey = keyof TradeRecord;

function formatDate(ts: string): string {
  try {
    return new Date(ts).toLocaleString("en-US", {
      month: "short", day: "numeric",
      hour: "2-digit", minute: "2-digit",
    });
  } catch {
    return ts;
  }
}

function formatPrice(v: number | null | undefined): string {
  if (v == null) return "—";
  return "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}

function formatPnl(v: number): string {
  const sign = v >= 0 ? "+" : "";
  return sign + "$" + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function TradeTable({ trades }: TradeTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("entry_time");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(0);
  const PAGE_SIZE = 25;

  if (!trades || trades.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground text-sm">
        No trades to display
      </div>
    );
  }

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir(sortDir === "asc" ? "desc" : "asc");
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  };

  const sorted = [...trades].sort((a, b) => {
    const av = a[sortKey];
    const bv = b[sortKey];
    if (typeof av === "number" && typeof bv === "number") {
      return sortDir === "asc" ? av - bv : bv - av;
    }
    return sortDir === "asc"
      ? String(av).localeCompare(String(bv))
      : String(bv).localeCompare(String(av));
  });

  const totalPages = Math.ceil(sorted.length / PAGE_SIZE);
  const paginated = sorted.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  const SortIcon = ({ col }: { col: SortKey }) => (
    <span className="ml-1 text-muted-foreground text-xs">
      {sortKey === col ? (sortDir === "asc" ? "↑" : "↓") : "↕"}
    </span>
  );

  return (
    <div className="space-y-2">
      <div className="overflow-x-auto rounded-lg border border-border">
        <Table>
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              {[
                { key: "entry_time", label: "Entry" },
                { key: "exit_time", label: "Exit" },
                { key: "direction", label: "Dir" },
                { key: "entry_price", label: "Entry $" },
                { key: "exit_price", label: "Exit $" },
                { key: "stop_loss", label: "SL" },
                { key: "take_profit", label: "TP" },
                { key: "pnl_usdt", label: "P&L $" },
                { key: "pnl_pct", label: "P&L %" },
                { key: "exit_reason", label: "Reason" },
              ].map(({ key, label }) => (
                <TableHead
                  key={key}
                  className="text-xs text-muted-foreground cursor-pointer hover:text-foreground select-none whitespace-nowrap"
                  onClick={() => toggleSort(key as SortKey)}
                >
                  {label}<SortIcon col={key as SortKey} />
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {paginated.map((trade, i) => {
              const isProfit = trade.pnl_usdt >= 0;
              return (
                <TableRow
                  key={i}
                  className={cn(
                    "border-border text-xs hover:bg-secondary/50 transition-colors",
                    isProfit ? "bg-profit/5" : "bg-loss/5"
                  )}
                >
                  <TableCell className="whitespace-nowrap text-muted-foreground">
                    {formatDate(trade.entry_time)}
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground">
                    {formatDate(trade.exit_time)}
                  </TableCell>
                  <TableCell>
                    <Badge
                      variant="outline"
                      className={cn(
                        "text-xs border-0",
                        trade.direction === "Long"
                          ? "bg-profit/20 text-profit"
                          : "bg-loss/20 text-loss"
                      )}
                    >
                      {trade.direction}
                    </Badge>
                  </TableCell>
                  <TableCell className="font-mono">{formatPrice(trade.entry_price)}</TableCell>
                  <TableCell className="font-mono">{formatPrice(trade.exit_price)}</TableCell>
                  <TableCell className="font-mono text-muted-foreground">{formatPrice(trade.stop_loss)}</TableCell>
                  <TableCell className="font-mono text-muted-foreground">{formatPrice(trade.take_profit)}</TableCell>
                  <TableCell className={cn("font-mono font-medium", isProfit ? "text-profit" : "text-loss")}>
                    {formatPnl(trade.pnl_usdt)}
                  </TableCell>
                  <TableCell className={cn("font-mono", isProfit ? "text-profit" : "text-loss")}>
                    {(trade.pnl_pct >= 0 ? "+" : "") + trade.pnl_pct.toFixed(2)}%
                  </TableCell>
                  <TableCell>
                    <Badge variant="secondary" className="text-xs">
                      {trade.exit_reason}
                    </Badge>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-muted-foreground px-1">
          <span>
            Showing {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, trades.length)} of {trades.length} trades
          </span>
          <div className="flex gap-2">
            <button
              disabled={page === 0}
              onClick={() => setPage(page - 1)}
              className="px-2 py-1 bg-secondary rounded hover:bg-accent disabled:opacity-40 transition-colors"
            >
              ← Prev
            </button>
            <span className="px-2 py-1">
              {page + 1} / {totalPages}
            </span>
            <button
              disabled={page === totalPages - 1}
              onClick={() => setPage(page + 1)}
              className="px-2 py-1 bg-secondary rounded hover:bg-accent disabled:opacity-40 transition-colors"
            >
              Next →
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
