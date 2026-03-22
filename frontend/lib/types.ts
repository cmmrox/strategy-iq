// ── Agent Types ────────────────────────────────────────────────────────────────

export interface StrategySummary {
  name: string;
  pillars: string[];
  parameters: Record<string, string | number>;
}

export interface AnalyzeResponse {
  session_id: string;
  summary: string;
  pillars: string[];
  parameters: Record<string, string | number>;
  python_code: string;
  pine_script: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  timestamp?: string;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  python_code?: string | null;
  pine_script?: string | null;
  strategy_summary?: StrategySummary | null;
  has_code_update: boolean;
}

export interface SessionState {
  session_id: string;
  strategy_name: string;
  python_code?: string | null;
  pine_script?: string | null;
  strategy_summary?: StrategySummary | null;
  chat_history: ChatMessage[];
}

// ── Backtest Types ─────────────────────────────────────────────────────────────

export interface BacktestConfig {
  session_id: string;
  symbol: string;
  exchange: string;
  timeframes: string[];
  start_date: string;
  end_date: string;
  initial_capital: number;
  commission: number;
  slippage: number;
  params?: Record<string, unknown>;
}

export interface TradeRecord {
  entry_time: string;
  exit_time: string;
  direction: "Long" | "Short";
  entry_price: number;
  exit_price: number;
  stop_loss?: number | null;
  take_profit?: number | null;
  pnl_usdt: number;
  pnl_pct: number;
  exit_reason: string;
}

export interface BacktestStats {
  total_return_pct: number;
  total_pnl_usdt: number;
  final_value_usdt: number;
  initial_capital: number;
  total_trades: number;
  winning_trades: number;
  losing_trades: number;
  win_rate_pct: number;
  profit_factor: number;
  max_drawdown_pct: number;
  sharpe_ratio: number;
  avg_win_usdt: number;
  avg_loss_usdt: number;
  expectancy_usdt: number;
  best_trade_usdt: number;
  worst_trade_usdt: number;
}

export interface CandlePoint {
  time: number; // unix seconds
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface EquityPoint {
  timestamp: string;
  value: number;
}

export interface MonthlyPnlPoint {
  month: string;
  pnl_usdt: number;
  pnl_pct: number;
}

export interface TimeframeResult {
  stats: BacktestStats;
  equity_curve: EquityPoint[];
  monthly_pnl: MonthlyPnlPoint[];
  trades: TradeRecord[];
  candles?: CandlePoint[];
  error?: string;
}

export interface BacktestResponse {
  run_id: number;
  session_id: string;
  symbol: string;
  timeframes: string[];
  results: Record<string, TimeframeResult>;
  ai_analysis?: string | null;
}

// ── History Types ──────────────────────────────────────────────────────────────

export interface HistoryRunSummary {
  id: number;
  session_id: string;
  strategy_name: string;
  symbol: string;
  exchange: string;
  timeframes: string[];
  start_date: string;
  end_date: string;
  initial_capital: number;
  ai_analysis?: string | null;
  created_at: string;
  summary_stats: Partial<BacktestStats> & { timeframe?: string };
}

export interface HistoryListResponse {
  runs: HistoryRunSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface HistoryRunDetail extends HistoryRunSummary {
  python_code?: string | null;
  pine_script?: string | null;
  results: Record<string, TimeframeResult>;
}

// ── Convenience alias for history page ────────────────────────────────────────

/** Flat view of a history run (convenience alias). */
export interface HistoryItem {
  id: number;
  session_id: string;
  strategy_name: string;
  symbol: string;
  exchange: string;
  timeframes: string[];
  start_date: string;
  end_date: string;
  initial_capital: number;
  total_return_pct?: number;
  win_rate_pct?: number;
  total_trades?: number;
  created_at: string;
}
