"use client";

import { useState } from "react";
import { getSkillDiff, getSkillVersion, type SkillVersion } from "@/lib/sim-api";

interface SkillViewerProps {
  content: string;
  versionCount: number;
  versions: SkillVersion[];
  highlightVersion?: number;
}

function DiffView({ diff }: { diff: string }) {
  const lines = diff.split("\n");
  return (
    <pre className="text-xs overflow-auto p-2 bg-background rounded border border-border max-h-[400px]">
      {lines.map((line, i) => {
        const cls = line.startsWith("+") && !line.startsWith("+++")
          ? "bg-green-500/20 text-green-300"
          : line.startsWith("-") && !line.startsWith("---")
          ? "bg-red-500/20 text-red-300"
          : line.startsWith("@@")
          ? "text-blue-400"
          : "text-muted-foreground";
        return (
          <div key={i} className={cls}>
            {line || " "}
          </div>
        );
      })}
    </pre>
  );
}

export function SkillViewer({ content, versionCount, versions, highlightVersion }: SkillViewerProps) {
  const [showRaw, setShowRaw] = useState(false);
  const [compareVersion, setCompareVersion] = useState<number | null>(null);
  const [diff, setDiff] = useState<string | null>(null);
  const [loadingDiff, setLoadingDiff] = useState(false);
  const [viewingVersion, setViewingVersion] = useState<{ n: number; content: string } | null>(null);

  async function handleCompare() {
    if (!compareVersion) return;
    setLoadingDiff(true);
    try {
      const result = await getSkillDiff(compareVersion, versionCount + 1);
      setDiff(result.diff || "(No differences)");
    } catch {
      setDiff("Failed to load diff");
    } finally {
      setLoadingDiff(false);
    }
  }

  async function handleViewVersion(n: number) {
    try {
      const result = await getSkillVersion(n);
      setViewingVersion({ n, content: result.content });
    } catch {
      // ignore
    }
  }

  const displayContent = viewingVersion ? viewingVersion.content : content;

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-border flex-shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-foreground">SKILL.md</span>
          {versionCount > 0 && (
            <span className="text-xs bg-purple-500/20 text-purple-400 px-1.5 py-0.5 rounded">
              v{versionCount}
            </span>
          )}
          {highlightVersion && (
            <span className="text-xs bg-yellow-500/20 text-yellow-400 px-1.5 py-0.5 rounded animate-pulse">
              Updated!
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          {viewingVersion && (
            <button
              onClick={() => setViewingVersion(null)}
              className="text-xs text-blue-400 hover:underline"
            >
              ← Current
            </button>
          )}
          <button
            onClick={() => setShowRaw(!showRaw)}
            className="text-xs text-muted-foreground hover:text-foreground px-1.5 py-0.5 rounded hover:bg-secondary"
          >
            {showRaw ? "Rendered" : "Raw"}
          </button>
        </div>
      </div>

      {/* Version history */}
      {versions.length > 0 && (
        <div className="px-3 py-2 border-b border-border flex-shrink-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs text-muted-foreground">History:</span>
            {versions.slice(-6).map((v) => (
              <button
                key={v.version}
                onClick={() => handleViewVersion(v.version)}
                title={v.reason}
                className={`text-xs px-1.5 py-0.5 rounded border transition-colors ${
                  viewingVersion?.n === v.version
                    ? "border-purple-500 bg-purple-500/20 text-purple-300"
                    : "border-border text-muted-foreground hover:border-purple-500/50 hover:text-foreground"
                }`}
              >
                v{v.version}
              </button>
            ))}
          </div>

          {/* Compare */}
          {versions.length > 1 && !diff && (
            <div className="flex items-center gap-2 mt-2">
              <select
                className="text-xs bg-background border border-border rounded px-1.5 py-0.5 text-foreground"
                value={compareVersion ?? ""}
                onChange={(e) => setCompareVersion(Number(e.target.value) || null)}
              >
                <option value="">Compare from version...</option>
                {versions.map((v) => (
                  <option key={v.version} value={v.version}>
                    v{v.version} — {new Date(v.timestamp).toLocaleDateString()}
                  </option>
                ))}
              </select>
              {compareVersion && (
                <button
                  onClick={handleCompare}
                  disabled={loadingDiff}
                  className="text-xs text-blue-400 hover:underline disabled:opacity-50"
                >
                  {loadingDiff ? "Loading..." : "Show Diff"}
                </button>
              )}
            </div>
          )}

          {diff && (
            <div className="mt-2">
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs text-muted-foreground">
                  Diff v{compareVersion} → current
                </span>
                <button
                  onClick={() => { setDiff(null); setCompareVersion(null); }}
                  className="text-xs text-muted-foreground hover:text-foreground"
                >
                  Close
                </button>
              </div>
              <DiffView diff={diff} />
            </div>
          )}
        </div>
      )}

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-3">
        {viewingVersion && (
          <div className="text-xs text-muted-foreground mb-2 italic">Viewing v{viewingVersion.n} snapshot</div>
        )}
        {showRaw ? (
          <pre className="text-xs text-muted-foreground whitespace-pre-wrap font-mono">{displayContent}</pre>
        ) : (
          <div className="text-xs space-y-2 prose prose-invert prose-sm max-w-none">
            {displayContent.split("\n").map((line, i) => {
              if (line.startsWith("# ")) {
                return <h1 key={i} className="text-sm font-bold text-foreground mt-0">{line.slice(2)}</h1>;
              }
              if (line.startsWith("## ")) {
                return <h2 key={i} className="text-xs font-semibold text-foreground mt-3 mb-1 border-b border-border pb-1">{line.slice(3)}</h2>;
              }
              if (line.startsWith("- ")) {
                return <div key={i} className="text-muted-foreground pl-2 flex gap-1"><span>•</span><span>{line.slice(2)}</span></div>;
              }
              if (line.startsWith("*") && line.endsWith("*")) {
                return <p key={i} className="text-muted-foreground italic">{line.replace(/^\*|\*$/g, "")}</p>;
              }
              if (line === "") {
                return <div key={i} className="h-1" />;
              }
              return <p key={i} className="text-muted-foreground">{line}</p>;
            })}
          </div>
        )}
      </div>
    </div>
  );
}
