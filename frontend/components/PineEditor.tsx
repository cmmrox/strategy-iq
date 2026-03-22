"use client";

import dynamic from "next/dynamic";
import { useRef } from "react";

// Monaco loads client-side only (no SSR)
const MonacoEditor = dynamic(() => import("@monaco-editor/react"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full bg-[#1e1e1e] flex items-center justify-center">
      <div className="text-muted-foreground text-sm">Loading editor...</div>
    </div>
  ),
});

const PINE_SCRIPT_PLACEHOLDER = `// Paste your Pine Script strategy here
// Example:
//@version=5
strategy("EMA Crossover", overlay=true)

ema_fast = ta.ema(close, 9)
ema_slow = ta.ema(close, 21)
rsi = ta.rsi(close, 14)

longCondition = ta.crossover(ema_fast, ema_slow) and rsi < 70
shortCondition = ta.crossunder(ema_fast, ema_slow) and rsi > 30

if (longCondition)
    strategy.entry("Long", strategy.long)

if (shortCondition)
    strategy.close("Long")
`;

interface PineEditorProps {
  value: string;
  onChange: (value: string) => void;
  readOnly?: boolean;
}

export function PineEditor({ value, onChange, readOnly = false }: PineEditorProps) {
  const editorRef = useRef<unknown>(null);

  function handleEditorDidMount(editor: unknown) {
    editorRef.current = editor;
  }

  return (
    <div className="w-full h-full rounded-lg overflow-hidden border border-border">
      <MonacoEditor
        height="100%"
        defaultLanguage="plaintext"
        theme="vs-dark"
        value={value || PINE_SCRIPT_PLACEHOLDER}
        onChange={(v) => onChange(v || "")}
        onMount={handleEditorDidMount}
        options={{
          fontSize: 13,
          fontFamily: "var(--font-geist-mono), 'JetBrains Mono', 'Fira Code', monospace",
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          wordWrap: "on",
          lineNumbers: "on",
          renderLineHighlight: "all",
          bracketPairColorization: { enabled: true },
          smoothScrolling: true,
          readOnly,
          padding: { top: 12, bottom: 12 },
          automaticLayout: true,
        }}
      />
    </div>
  );
}

export function PythonCodeViewer({ code }: { code: string }) {
  return (
    <div className="w-full h-full rounded-lg overflow-hidden border border-border">
      <MonacoEditor
        height="100%"
        defaultLanguage="python"
        theme="vs-dark"
        value={code}
        options={{
          fontSize: 13,
          fontFamily: "var(--font-geist-mono), 'JetBrains Mono', 'Fira Code', monospace",
          minimap: { enabled: false },
          scrollBeyondLastLine: false,
          wordWrap: "on",
          lineNumbers: "on",
          readOnly: true,
          padding: { top: 12, bottom: 12 },
          automaticLayout: true,
        }}
      />
    </div>
  );
}
