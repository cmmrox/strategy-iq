const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface SimRunRequest {
  session_id: string;
  symbol: string;
  exchange: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  params?: Record<string, unknown>;
}

export interface SimEvent {
  id?: number;
  event_type: string;
  bar_index?: number;
  bar_time?: string;
  payload: Record<string, unknown>;
  created_at?: string;
}

export interface SimRunStatus {
  id: number;
  session_id: string;
  strategy_name: string;
  symbol: string;
  timeframe: string;
  start_date: string;
  end_date: string;
  initial_capital: number;
  status: string;
  total_signals: number;
  skipped_signals: number;
  total_trades: number;
  win_rate_pct: number;
  total_return_pct: number;
  skill_version_start: number;
  skill_version_end: number;
  error_message?: string;
  created_at: string;
  completed_at?: string;
}

export interface SkillVersion {
  version: number;
  timestamp: string;
  reason: string;
  snapshot_file: string;
}

async function fetchJSON<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const b = await res.json();
      msg = b.detail || msg;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export async function startSimulation(
  req: SimRunRequest
): Promise<{ run_id: number; status: string }> {
  return fetchJSON("/api/simulation/run", { method: "POST", body: JSON.stringify(req) });
}

export async function getSimulationStatus(runId: number): Promise<SimRunStatus> {
  return fetchJSON(`/api/simulation/${runId}/status`);
}

export async function getSimulationEvents(
  runId: number,
  limit = 500,
  offset = 0
): Promise<{ events: SimEvent[]; total: number }> {
  return fetchJSON(`/api/simulation/${runId}/events?limit=${limit}&offset=${offset}`);
}

export async function getCurrentSkill(): Promise<{ content: string; versions: number }> {
  return fetchJSON("/api/simulation/skill/current");
}

export async function getSkillVersions(): Promise<{ versions: SkillVersion[] }> {
  return fetchJSON("/api/simulation/skill/versions");
}

export async function getSkillDiff(v1: number, v2: number): Promise<{ diff: string }> {
  return fetchJSON(`/api/simulation/skill/diff/${v1}/${v2}`);
}

export async function getSkillVersion(n: number): Promise<{ content: string; version: number }> {
  return fetchJSON(`/api/simulation/skill/version/${n}`);
}

export async function listSimulationRuns(
  sessionId?: string
): Promise<{ runs: SimRunStatus[] }> {
  const qs = sessionId ? `?session_id=${sessionId}` : "";
  return fetchJSON(`/api/simulation/runs${qs}`);
}

export async function deleteSimulationRun(runId: number): Promise<void> {
  await fetchJSON(`/api/simulation/${runId}`, { method: "DELETE" });
}

export function createEventSource(runId: number): EventSource {
  return new EventSource(`${API_BASE}/api/simulation/${runId}/events/stream`);
}
