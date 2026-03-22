"use client";

import { useEffect, useRef, useMemo } from "react";
import {
  createChart,
  ColorType,
  CrosshairMode,
  type IChartApi,
  type SeriesMarker,
  type Time,
} from "lightweight-charts";
import type { CandlePoint, TradeRecord } from "@/lib/types";

/* ─── helpers ─────────────────────────────────────────────────────────────── */

/** Parse backend trade timestamps (various string formats) → unix seconds */
function parseTime(raw: string): number {
  let s = raw.trim().replace(" ", "T");
  if (!s.endsWith("Z") && !s.match(/[+-]\d{2}:\d{2}$/)) s += "Z";
  const ms = new Date(s).getTime();
  return Number.isFinite(ms) ? Math.floor(ms / 1000) : 0;
}

function buildMarkers(trades: TradeRecord[]): SeriesMarker<Time>[] {
  const markers: SeriesMarker<Time>[] = [];

  for (const trade of trades) {
    const entryTs = parseTime(trade.entry_time) as Time;
    const exitTs  = parseTime(trade.exit_time)  as Time;
    if (!entryTs || !exitTs) continue;

    const isLong   = trade.direction === "Long";
    const isProfit = trade.pnl_usdt  >= 0;

    /* Entry marker — blue arrow pointing direction of trade */
    markers.push({
      time:     entryTs,
      position: isLong ? "belowBar" : "aboveBar",
      color:    "#3b82f6",
      shape:    isLong ? "arrowUp" : "arrowDown",
      text:     `▶ Entry @ $${trade.entry_price.toFixed(2)}`,
      size:     1,
    });

    /* Exit marker — green (profit) or red (loss) */
    markers.push({
      time:     exitTs,
      position: isLong ? "aboveBar" : "belowBar",
      color:    isProfit ? "#22c55e" : "#ef4444",
      shape:    isLong ? "arrowDown" : "arrowUp",
      text:     `✖ Exit ${isProfit ? "+" : ""}$${trade.pnl_usdt.toFixed(2)}`,
      size:     1,
    });
  }

  /* lightweight-charts requires markers sorted by time */
  return markers.sort((a, b) => (a.time as number) - (b.time as number));
}

/* ─── component ───────────────────────────────────────────────────────────── */

interface TradeChartProps {
  candles: CandlePoint[];
  trades:  TradeRecord[];
}

export function TradeChart({ candles, trades }: TradeChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef     = useRef<IChartApi | null>(null);

  const markers = useMemo(() => buildMarkers(trades), [trades]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || candles.length === 0) return;

    /* ── create chart ─────────────────────────────────────────────────────── */
    const chart = createChart(el, {
      layout: {
        background: { type: ColorType.Solid, color: "#0f172a" },
        textColor:  "#94a3b8",
        fontSize:   11,
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: {
        borderColor: "#1e293b",
        scaleMargins: { top: 0.05, bottom: 0.2 },
      },
      timeScale: {
        borderColor:    "#1e293b",
        timeVisible:    true,
        secondsVisible: false,
      },
      width:  el.clientWidth,
      height: 520,
    });
    chartRef.current = chart;

    /* ── candlestick series ───────────────────────────────────────────────── */
    const candleSeries = chart.addCandlestickSeries({
      upColor:      "#22c55e",
      downColor:    "#ef4444",
      borderVisible: false,
      wickUpColor:   "#22c55e",
      wickDownColor: "#ef4444",
    });

    candleSeries.setData(
      candles.map((c) => ({
        time:  c.time as Time,
        open:  c.open,
        high:  c.high,
        low:   c.low,
        close: c.close,
      }))
    );

    /* ── volume histogram ─────────────────────────────────────────────────── */
    const volSeries = chart.addHistogramSeries({
      color:        "#94a3b830",
      priceFormat:  { type: "volume" },
      priceScaleId: "vol",
    });
    chart.priceScale("vol").applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });
    volSeries.setData(
      candles.map((c) => ({
        time:  c.time as Time,
        value: c.volume,
        color: c.close >= c.open ? "#22c55e30" : "#ef444430",
      }))
    );

    /* ── trade markers ────────────────────────────────────────────────────── */
    if (markers.length > 0) {
      candleSeries.setMarkers(markers);
    }

    chart.timeScale().fitContent();

    /* ── responsive resize ────────────────────────────────────────────────── */
    const ro = new ResizeObserver(() => {
      if (el && chartRef.current) {
        chartRef.current.applyOptions({ width: el.clientWidth });
      }
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [candles, markers]);

  if (candles.length === 0) {
    return (
      <div className="flex items-center justify-center h-64 text-muted-foreground text-sm">
        No candle data available
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Legend */}
      <div className="flex flex-wrap gap-4 text-xs text-muted-foreground px-1">
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-3 h-3 rounded-sm bg-[#3b82f6]" />
          Entry (Long ↑ / Short ↓)
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-3 h-3 rounded-sm bg-[#22c55e]" />
          Profitable Exit
        </span>
        <span className="flex items-center gap-1.5">
          <span className="inline-block w-3 h-3 rounded-sm bg-[#ef4444]" />
          Loss Exit
        </span>
        <span className="ml-auto">
          {trades.length} trade{trades.length !== 1 ? "s" : ""} plotted
        </span>
      </div>

      {/* Chart */}
      <div ref={containerRef} className="w-full rounded-lg overflow-hidden border border-border" />
    </div>
  );
}
