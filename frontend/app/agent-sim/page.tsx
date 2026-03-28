"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { SimConfig } from "@/components/sim/SimConfig";
import { EventFeed } from "@/components/sim/EventFeed";
import { SkillViewer } from "@/components/sim/SkillViewer";
import { AgentStats } from "@/components/sim/AgentStats";
import {
  startSimulation,
  getCurrentSkill,
  getSkillVersions,
  listSimulationRuns,
  createEventSource,
  type SimEvent,
  type SimRunStatus,
  type SkillVersion,
} from "@/lib/sim-api";

const SESSION_KEY = "strategyiq_session_id";

function getSessionId(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(SESSION_KEY) || "";
}

export default function AgentSimPage() {
  const [sessionId, setSessionId] = useState("");
  const [events, setEvents] = useState<SimEvent[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const [pastRuns, setPastRuns] = useState<SimRunStatus[]>([]);
  const [skillContent, setSkillContent] = useState("");
  const [skillVersions, setSkillVersions] = useState<SkillVersion[]>([]);
  const [skillVersionCount, setSkillVersionCount] = useState(0);
  const [highlightSkillVersion, setHighlightSkillVersion] = useState<number | undefined>();
  const esRef = useRef<EventSource | null>(null);

  // Live stats derived from events
  const [stats, setStats] = useState({
    totalSignals: 0,
    placed: 0,
    skipped: 0,
    winRate: 0,
    returnPct: 0,
    skillUpdates: 0,
    status: "idle",
  });

  useEffect(() => {
    const sid = getSessionId();
    setSessionId(sid);
    loadSkill();
    loadPastRuns();
  }, []);

  async function loadSkill() {
    try {
      const result = await getCurrentSkill();
      setSkillContent(result.content);
      setSkillVersionCount(result.versions);
      const vResult = await getSkillVersions();
      setSkillVersions(vResult.versions);
    } catch {}
  }

  async function loadPastRuns() {
    try {
      const result = await listSimulationRuns();
      setPastRuns(result.runs);
    } catch {}
  }

  function updateStatsFromEvent(event: SimEvent) {
    const p = event.payload;
    const type = event.event_type;

    setStats((prev) => {
      const next = { ...prev };
      if (type === "simulation_started") next.status = "running";
      if (type === "signal_generated") next.totalSignals += 1;
      if (type === "agent_decision") {
        if (p.action === "place") next.placed += 1;
        else next.skipped += 1;
      }
      if (type === "skill_updated") next.skillUpdates += 1;
      if (type === "simulation_complete") {
        next.status = "complete";
        next.winRate = (p.win_rate_pct as number) ?? 0;
        next.returnPct = (p.total_return_pct as number) ?? 0;
      }
      if (type === "simulation_error") next.status = "failed";
      if (type === "trade_closed") {
        const s = p.stats as Record<string, number> | undefined;
        if (s) {
          next.winRate = s.win_rate_pct ?? prev.winRate;
          next.returnPct = s.total_return_pct ?? prev.returnPct;
        }
      }
      return next;
    });
  }

  const handleRun = useCallback(
    async (config: {
      symbol: string;
      exchange: string;
      timeframe: string;
      start_date: string;
      end_date: string;
      initial_capital: number;
    }) => {
      if (!sessionId) return;
      setEvents([]);
      setIsRunning(true);
      setStats({ totalSignals: 0, placed: 0, skipped: 0, winRate: 0, returnPct: 0, skillUpdates: 0, status: "starting" });

      try {
        const { run_id } = await startSimulation({ session_id: sessionId, ...config });

        // Close any existing SSE
        esRef.current?.close();
        const es = createEventSource(run_id);
        esRef.current = es;

        es.onmessage = (e) => {
          try {
            const data = JSON.parse(e.data) as SimEvent;
            if (data.event_type === "heartbeat") return;
            if (data.event_type === "stream_end") {
              es.close();
              setIsRunning(false);
              loadPastRuns();
              return;
            }
            setEvents((prev) => [...prev, data]);
            updateStatsFromEvent(data);

            if (data.event_type === "skill_updated") {
              const version = data.payload.version as number;
              setHighlightSkillVersion(version);
              loadSkill();
              setTimeout(() => setHighlightSkillVersion(undefined), 5000);
            }
          } catch {}
        };

        es.onerror = () => {
          es.close();
          setIsRunning(false);
          loadPastRuns();
        };
      } catch (err) {
        setIsRunning(false);
        setStats((prev) => ({ ...prev, status: "failed" }));
      }
    },
    [sessionId]
  );

  function handleRunSelect(run: SimRunStatus) {
    // Load past run events would require fetching from API
    // For now just show the run status
  }

  return (
    <div className="flex flex-col h-screen overflow-hidden">
      {/* Main 3-panel area */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left panel — Config */}
        <div className="w-72 flex-shrink-0 border-r border-border overflow-hidden flex flex-col">
          <SimConfig
            sessionId={sessionId}
            onRun={handleRun}
            isRunning={isRunning}
            pastRuns={pastRuns}
            onRunSelect={handleRunSelect}
            onRunsRefresh={loadPastRuns}
          />
        </div>

        {/* Center panel — Event Feed */}
        <div className="flex-1 flex flex-col overflow-hidden border-r border-border">
          <div className="px-3 py-2 border-b border-border flex-shrink-0">
            <h2 className="text-xs font-semibold text-foreground">Live Events</h2>
          </div>
          <EventFeed
            events={events}
            onSkillUpdateClick={(v) => {
              setHighlightSkillVersion(v);
              setTimeout(() => setHighlightSkillVersion(undefined), 3000);
            }}
          />
        </div>

        {/* Right panel — Skill Viewer */}
        <div className="w-80 flex-shrink-0 overflow-hidden flex flex-col">
          <SkillViewer
            content={skillContent || "Loading SKILL.md..."}
            versionCount={skillVersionCount}
            versions={skillVersions}
            highlightVersion={highlightSkillVersion}
          />
        </div>
      </div>

      {/* Bottom stats bar */}
      <AgentStats
        totalSignals={stats.totalSignals}
        placed={stats.placed}
        skipped={stats.skipped}
        winRate={stats.winRate}
        returnPct={stats.returnPct}
        skillUpdates={stats.skillUpdates}
        status={stats.status}
      />
    </div>
  );
}
