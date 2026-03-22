"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { PineEditor } from "@/components/PineEditor";
import { AgentChat } from "@/components/AgentChat";
import { StrategySummaryPanel } from "@/components/StrategySummary";
import { getOrCreateSessionId } from "@/lib/session";
import { analyzePineScript, sendChatMessage, getSessionState, generatePineScript } from "@/lib/api";
import type { ChatMessage, StrategySummary, AnalyzeResponse } from "@/lib/types";
import { Loader2, Zap, Code2, RefreshCw } from "lucide-react";

export default function WorkspacePage() {
  const [sessionId, setSessionId] = useState<string>("");
  const [pineCode, setPineCode] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [strategy, setStrategy] = useState<{
    name: string;
    summary: StrategySummary | null;
    pythonCode: string | null;
    pineScript: string | null;
  }>({
    name: "",
    summary: null,
    pythonCode: null,
    pineScript: null,
  });
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isChatLoading, setIsChatLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const initialized = useRef(false);

  // Initialize session
  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;
    const id = getOrCreateSessionId();
    setSessionId(id);

    // Load existing session state from backend
    getSessionState(id).then((state) => {
      if (state.python_code) {
        setStrategy({
          name: state.strategy_name,
          summary: state.strategy_summary || null,
          pythonCode: state.python_code,
          pineScript: state.pine_script || null,
        });
        if (state.pine_script) setPineCode(state.pine_script);
      }
      if (state.chat_history?.length) {
        setMessages(
          state.chat_history.map((m) => ({
            ...m,
            timestamp: new Date().toISOString(),
          }))
        );
      }
    }).catch(() => {
      // Silently ignore if backend not available
    });
  }, []);

  const handleAnalyze = async () => {
    if (!pineCode.trim() || isAnalyzing) return;
    setIsAnalyzing(true);
    setError(null);

    try {
      const result: AnalyzeResponse = await analyzePineScript(sessionId, pineCode);
      setStrategy({
        name: result.pillars[0] ? `${result.pillars[0]} Strategy` : "Custom Strategy",
        summary: {
          name: "Analyzed Strategy",
          pillars: result.pillars,
          parameters: result.parameters,
        },
        pythonCode: result.python_code,
        pineScript: result.pine_script,
      });

      // Add analysis result as assistant message
      const analysisMsg: ChatMessage = {
        role: "assistant",
        content: `**Strategy Analysis Complete** ✅\n\n${result.summary}\n\n**Pillars:** ${result.pillars.join(", ")}\n\n**Parameters:** ${Object.entries(result.parameters).map(([k, v]) => `${k}=${v}`).join(", ")}`,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, analysisMsg]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Analysis failed";
      setError(msg);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleChat = useCallback(async (message: string) => {
    // Optimistically add user message
    const userMsg: ChatMessage = {
      role: "user",
      content: message,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsChatLoading(true);
    setError(null);

    try {
      const result = await sendChatMessage(sessionId, message);
      const assistantMsg: ChatMessage = {
        role: "assistant",
        content: result.reply,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);

      if (result.has_code_update) {
        setStrategy((prev) => ({
          ...prev,
          pythonCode: result.python_code || prev.pythonCode,
          pineScript: result.pine_script || prev.pineScript,
          summary: result.strategy_summary || prev.summary,
        }));
      }
    } catch (err) {
      const errMsg = err instanceof Error ? err.message : "Chat failed";
      setError(errMsg);
      const errMsgObj: ChatMessage = {
        role: "assistant",
        content: `⚠ Error: ${errMsg}`,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errMsgObj]);
    } finally {
      setIsChatLoading(false);
    }
  }, [sessionId]);

  const handleRegeneratePine = async () => {
    try {
      const result = await generatePineScript(sessionId);
      setStrategy((prev) => ({ ...prev, pineScript: result.pine_script }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate Pine Script");
    }
  };

  return (
    <div className="h-screen flex flex-col overflow-hidden">
      {/* Top bar */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-border bg-card flex-shrink-0">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-semibold text-foreground">Workspace</h2>
          {strategy.name && (
            <Badge variant="secondary" className="text-xs">
              {strategy.name}
            </Badge>
          )}
        </div>
        <div className="flex items-center gap-2">
          {error && (
            <span className="text-xs text-loss px-2">{error}</span>
          )}
          {sessionId && (
            <span className="text-xs text-muted-foreground font-mono hidden md:block">
              Session: {sessionId.slice(0, 8)}…
            </span>
          )}
        </div>
      </div>

      {/* 3-Panel layout */}
      <div className="flex-1 grid grid-cols-[1fr_320px_280px] overflow-hidden">
        {/* Panel 1: Pine Script Editor */}
        <div className="flex flex-col border-r border-border overflow-hidden">
          {/* Editor header */}
          <div className="flex items-center justify-between px-3 py-2 bg-card/50 border-b border-border flex-shrink-0">
            <div className="flex items-center gap-2">
              <Code2 className="w-3.5 h-3.5 text-muted-foreground" />
              <span className="text-xs font-medium text-muted-foreground">Pine Script Editor</span>
            </div>
            <Button
              onClick={handleAnalyze}
              disabled={isAnalyzing || !pineCode.trim()}
              size="sm"
              className="h-7 text-xs gap-1"
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="w-3 h-3 animate-spin" />
                  Analyzing...
                </>
              ) : (
                <>
                  <Zap className="w-3 h-3" />
                  Analyze Code
                </>
              )}
            </Button>
          </div>

          {/* Editor */}
          <div className="flex-1 overflow-hidden">
            <PineEditor value={pineCode} onChange={setPineCode} />
          </div>
        </div>

        {/* Panel 2: Agent Chat */}
        <div className="flex flex-col border-r border-border overflow-hidden">
          <div className="px-3 py-2 bg-card/50 border-b border-border flex-shrink-0">
            <span className="text-xs font-medium text-muted-foreground">AI Agent</span>
          </div>
          <div className="flex-1 overflow-hidden">
            <AgentChat
              messages={messages}
              onSendMessage={handleChat}
              isLoading={isChatLoading}
              hasStrategy={!!strategy.pythonCode}
            />
          </div>
        </div>

        {/* Panel 3: Strategy Summary */}
        <div className="flex flex-col overflow-hidden">
          <div className="px-3 py-2 bg-card/50 border-b border-border flex-shrink-0">
            <span className="text-xs font-medium text-muted-foreground">Strategy Info</span>
          </div>
          <div className="flex-1 overflow-hidden">
            <StrategySummaryPanel
              summary={strategy.summary}
              pythonCode={strategy.pythonCode}
              pineScript={strategy.pineScript}
              strategyName={strategy.name}
              onRegeneratePine={strategy.pythonCode ? handleRegeneratePine : undefined}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
