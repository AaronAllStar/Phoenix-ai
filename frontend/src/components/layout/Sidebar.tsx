"use client";

import { cn, getExpertColor, getExpertLabel } from "@/lib/utils";
import { useAppStore } from "@/stores/app";
import type { ActiveSection } from "@/types";
import {
  LayoutDashboard,
  Truck,
  BarChart3,
  Shield,
  Target,
  Puzzle,
  ChevronLeft,
  ChevronRight,
  Bot,
} from "lucide-react";

const NAV_ITEMS: { id: ActiveSection; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "cockpit", label: "Executive Cockpit", icon: LayoutDashboard },
  { id: "logistics", label: "Logistics Center", icon: Truck },
  { id: "data", label: "Data Studio", icon: BarChart3 },
  { id: "risk", label: "Risk Monitor", icon: Shield },
  { id: "strategy", label: "Strategy Sim", icon: Target },
  { id: "builder", label: "Agent Builder", icon: Puzzle },
];

const EXPERTS = [
  "executive_assistant",
  "logistics",
  "data_analysis",
  "risk_compliance",
  "strategic_planning",
] as const;

export function Sidebar() {
  const { activeSection, setActiveSection, sidebarOpen, toggleSidebar } = useAppStore();

  return (
    <aside
      className={cn(
        "flex h-screen flex-col border-r border-navy-100 bg-white transition-all duration-300",
        sidebarOpen ? "w-64" : "w-16"
      )}
    >
      <div className="flex h-16 items-center gap-3 border-b border-navy-100 px-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-phoenix-600 text-white">
          <Bot className="h-5 w-5" />
        </div>
        {sidebarOpen && (
          <span className="text-lg font-bold text-navy-900">Phoenix</span>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto py-4">
        <div className="space-y-1 px-2">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveSection(item.id)}
              className={cn(
                "flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                activeSection === item.id
                  ? "bg-phoenix-50 text-phoenix-700"
                  : "text-navy-500 hover:bg-navy-50 hover:text-navy-700"
              )}
              title={!sidebarOpen ? item.label : undefined}
            >
              <item.icon className="h-5 w-5 shrink-0" />
              {sidebarOpen && <span>{item.label}</span>}
            </button>
          ))}
        </div>

        {sidebarOpen && (
          <div className="mt-6 px-4">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-navy-400">
              Active Experts
            </p>
            <div className="space-y-2">
              {EXPERTS.map((name) => (
                <div key={name} className="flex items-center gap-2">
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: getExpertColor(name) }}
                  />
                  <span className="text-xs text-navy-600">{getExpertLabel(name)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </nav>

      <div className="border-t border-navy-100 p-2">
        <button
          onClick={toggleSidebar}
          className="flex w-full items-center justify-center rounded-lg p-2 text-navy-400 hover:bg-navy-50 hover:text-navy-600 transition-colors"
          aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
        >
          {sidebarOpen ? <ChevronLeft className="h-5 w-5" /> : <ChevronRight className="h-5 w-5" />}
        </button>
      </div>
    </aside>
  );
}
