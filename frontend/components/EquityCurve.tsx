"use client";

import {
  ResponsiveContainer,
  LineChart,
  BarChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  Cell,
} from "recharts";
import type { EquityPoint } from "@/lib/types";

interface EquityCurveProps {
  data: EquityPoint[];
  initialCapital: number;
}

function formatTimestamp(ts: string): string {
  try {
    return new Date(ts).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "2-digit",
    });
  } catch {
    return ts;
  }
}

function formatCurrency(v: number): string {
  return (
    "$" +
    v.toLocaleString("en-US", {
      minimumFractionDigits: 0,
      maximumFractionDigits: 0,
    })
  );
}

const EquityTooltip = ({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ value: number }>;
  label?: string;
}) => {
  if (active && payload && payload.length) {
    const value = payload[0].value;
    return (
      <div className="bg-popover border border-border rounded-lg px-3 py-2 shadow-lg">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="text-sm font-semibold text-foreground">{formatCurrency(value)}</p>
      </div>
    );
  }
  return null;
};

export function EquityCurve({ data, initialCapital }: EquityCurveProps) {
  if (!data || data.length === 0) {
    return (
      <div className="h-[250px] flex items-center justify-center text-muted-foreground text-sm">
        No equity data available
      </div>
    );
  }

  // Downsample to ~300 points for performance
  const maxPoints = 300;
  const step = Math.ceil(data.length / maxPoints);
  const sampled = data.filter((_, i) => i % step === 0 || i === data.length - 1);

  const chartData = sampled.map((p) => ({
    time: formatTimestamp(p.timestamp),
    value: p.value,
  }));

  const finalValue = data[data.length - 1]?.value ?? initialCapital;
  const isProfit = finalValue >= initialCapital;
  const lineColor = isProfit ? "#3fb950" : "#f85149";

  const minVal = Math.min(...sampled.map((p) => p.value));
  const maxVal = Math.max(...sampled.map((p) => p.value));
  const padding = (maxVal - minVal) * 0.05;

  return (
    <ResponsiveContainer width="100%" height={250}>
      <LineChart data={chartData} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#30363d" vertical={false} />
        <XAxis
          dataKey="time"
          tick={{ fill: "#8b949e", fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          interval="preserveStartEnd"
        />
        <YAxis
          tick={{ fill: "#8b949e", fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={formatCurrency}
          domain={[minVal - padding, maxVal + padding]}
          width={70}
        />
        <Tooltip content={<EquityTooltip />} />
        <ReferenceLine
          y={initialCapital}
          stroke="#484f58"
          strokeDasharray="4 4"
          strokeWidth={1}
        />
        <Line
          type="monotone"
          dataKey="value"
          stroke={lineColor}
          strokeWidth={2}
          dot={false}
          activeDot={{ r: 4, fill: lineColor, strokeWidth: 0 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

interface MonthlyPnlProps {
  data: Array<{ month: string; pnl_usdt: number; pnl_pct: number }>;
}

const MonthlyTooltip = ({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ value: number }>;
  label?: string;
}) => {
  if (active && payload && payload.length) {
    const value = payload[0].value;
    return (
      <div className="bg-popover border border-border rounded-lg px-3 py-2 shadow-lg">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p
          className={`text-sm font-semibold ${
            value >= 0 ? "text-[#3fb950]" : "text-[#f85149]"
          }`}
        >
          {value >= 0 ? "+" : ""}
          {formatCurrency(value)}
        </p>
      </div>
    );
  }
  return null;
};

export function MonthlyPnlChart({ data }: MonthlyPnlProps) {
  if (!data || data.length === 0) {
    return (
      <div className="h-[200px] flex items-center justify-center text-muted-foreground text-sm">
        No monthly data available
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} margin={{ top: 5, right: 10, left: 10, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#30363d" vertical={false} />
        <XAxis
          dataKey="month"
          tick={{ fill: "#8b949e", fontSize: 10 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          tick={{ fill: "#8b949e", fontSize: 10 }}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v: number) =>
            (v >= 0 ? "+" : "") + formatCurrency(v)
          }
          width={70}
        />
        <Tooltip content={<MonthlyTooltip />} />
        <ReferenceLine y={0} stroke="#484f58" strokeWidth={1} />
        <Bar dataKey="pnl_usdt" radius={[3, 3, 0, 0]}>
          {data.map((entry, index) => (
            <Cell
              key={`cell-${index}`}
              fill={entry.pnl_usdt >= 0 ? "#3fb950" : "#f85149"}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
