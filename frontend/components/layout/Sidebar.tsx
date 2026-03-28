"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  BarChart3,
  BrainCircuit,
  History,
  TrendingUp,
  Zap,
} from "lucide-react";

const navItems = [
  {
    href: "/workspace",
    label: "Workspace",
    icon: Zap,
    description: "Editor & AI Chat",
  },
  {
    href: "/backtest",
    label: "Backtest",
    icon: TrendingUp,
    description: "Configure & Run",
  },
  {
    href: "/history",
    label: "History",
    icon: History,
    description: "Past Runs",
  },
  {
    href: "/agent-sim",
    label: "Agent Sim",
    icon: BrainCircuit,
    description: "AI Trading Agent",
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-56 flex-shrink-0 bg-card border-r border-border flex flex-col h-screen">
      {/* Logo */}
      <div className="p-4 border-b border-border">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 bg-primary rounded-lg flex items-center justify-center">
            <BarChart3 className="w-4 h-4 text-primary-foreground" />
          </div>
          <div>
            <h1 className="font-bold text-sm text-foreground">StrategyIQ</h1>
            <p className="text-xs text-muted-foreground">AI Backtester</p>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-3 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-150 group",
                isActive
                  ? "bg-accent text-foreground"
                  : "text-muted-foreground hover:bg-secondary hover:text-foreground"
              )}
            >
              <Icon
                className={cn(
                  "w-4 h-4 flex-shrink-0",
                  isActive ? "text-primary" : "text-muted-foreground group-hover:text-foreground"
                )}
              />
              <div className="min-w-0">
                <div className="text-sm font-medium leading-none">{item.label}</div>
                <div className="text-xs text-muted-foreground mt-0.5">{item.description}</div>
              </div>
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="p-4 border-t border-border">
        <p className="text-xs text-muted-foreground text-center">
          Powered by Claude AI
        </p>
      </div>
    </aside>
  );
}
