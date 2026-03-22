/**
 * API client for the StrategyIQ backend.
 * All functions return typed responses.
 */
import type {
  AnalyzeResponse,
  ChatResponse,
  ChatMessage,
  SessionState,
  BacktestConfig,
  BacktestResponse,
  HistoryListResponse,
  HistoryRunDetail,
  HistoryRunSummary,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchJSON<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!res.ok) {
    let errorDetail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      errorDetail = body.detail || body.error || errorDetail;
    } catch {
      // ignore JSON parse error
    }
    throw new Error(errorDetail);
  }

  return res.json() as Promise<T>;
}

// ── Agent API ──────────────────────────────────────────────────────────────────

export async function analyzePineScript(
  sessionId: string,
  pineScript: string
): Promise<AnalyzeResponse> {
  return fetchJSON<AnalyzeResponse>("/api/agent/analyze", {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId, pine_script: pineScript }),
  });
}

export async function sendChatMessage(
  sessionId: string,
  message: string,
  backtestResults?: Record<string, unknown>
): Promise<ChatResponse> {
  return fetchJSON<ChatResponse>("/api/agent/chat", {
    method: "POST",
    body: JSON.stringify({
      session_id: sessionId,
      message,
      backtest_results: backtestResults,
    }),
  });
}

export async function generatePineScript(sessionId: string): Promise<{ session_id: string; pine_script: string }> {
  return fetchJSON("/api/agent/generate-pine", {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId }),
  });
}

export async function getSessionState(sessionId: string): Promise<SessionState> {
  return fetchJSON<SessionState>(`/api/agent/session/${sessionId}`);
}

export async function clearSession(sessionId: string): Promise<void> {
  await fetchJSON(`/api/agent/session/${sessionId}`, { method: "DELETE" });
}

// ── Backtest API ───────────────────────────────────────────────────────────────

export async function runBacktest(config: BacktestConfig): Promise<BacktestResponse> {
  return fetchJSON<BacktestResponse>("/api/backtest/run", {
    method: "POST",
    body: JSON.stringify(config),
  });
}

// ── History API ────────────────────────────────────────────────────────────────

export async function listHistory(params?: {
  session_id?: string;
  limit?: number;
  offset?: number;
}): Promise<HistoryListResponse> {
  const qs = new URLSearchParams();
  if (params?.session_id) qs.set("session_id", params.session_id);
  if (params?.limit) qs.set("limit", String(params.limit));
  if (params?.offset) qs.set("offset", String(params.offset));
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return fetchJSON<HistoryListResponse>(`/api/history${query}`);
}

export async function getHistoryRun(runId: number): Promise<HistoryRunDetail> {
  return fetchJSON<HistoryRunDetail>(`/api/history/${runId}`);
}

export async function deleteHistoryRun(runId: number): Promise<void> {
  await fetchJSON(`/api/history/${runId}`, { method: "DELETE" });
}

// ── Convenience aliases ────────────────────────────────────────────────────────

/** Alias: getHistory(sessionId) → GET /api/history?session_id=... */
export async function getHistory(sessionId: string): Promise<HistoryRunSummary[]> {
  const data = await listHistory({ session_id: sessionId, limit: 100 });
  return data.runs;
}

/** Alias: getBacktestResult(runId) → GET /api/history/{runId} */
export async function getBacktestResult(runId: number): Promise<BacktestResponse> {
  const detail = await getHistoryRun(runId);
  return {
    run_id: detail.id,
    session_id: detail.session_id,
    symbol: detail.symbol,
    timeframes: detail.timeframes,
    results: detail.results,
    ai_analysis: detail.ai_analysis,
  };
}

// ── Health ─────────────────────────────────────────────────────────────────────

export async function checkHealth(): Promise<{ status: string }> {
  return fetchJSON("/health");
}
