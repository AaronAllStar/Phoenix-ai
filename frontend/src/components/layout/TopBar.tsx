"use client";

import { useState, useRef, useEffect } from "react";
import { useAppStore } from "@/stores/app";
import { cn } from "@/lib/utils";
import type { ActiveSection } from "@/types";
import {
  Bell,
  Search,
  ChevronDown,
  Wifi,
  WifiOff,
  Check,
  Building2,
} from "lucide-react";

const TENANTS = [
  { id: "demo-acme", name: "ACME Corporation", initial: "A" },
  { id: "demo-healthco", name: "HealthCo Inc", initial: "H" },
  { id: "demo-logistics", name: "LogisticsPro", initial: "L" },
];

const SEARCH_SUGGESTIONS = [
  { text: "Show inventory status", section: "logistics" as ActiveSection },
  { text: "Analyze revenue trends", section: "data" as ActiveSection },
  { text: "Evaluate fraud risk", section: "risk" as ActiveSection },
  { text: "Run scenario analysis", section: "strategy" as ActiveSection },
  { text: "Summarize today's priorities", section: "cockpit" as ActiveSection },
];

export function TopBar() {
  const { tenantId, setTenantId, setActiveSection, connected } = useAppStore();
  const [tenantOpen, setTenantOpen] = useState(false);
  const [searchFocused, setSearchFocused] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const tenantRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLDivElement>(null);

  const current = TENANTS.find((t) => t.id === tenantId) || TENANTS[0];

  const filteredSuggestions = SEARCH_SUGGESTIONS.filter((s) =>
    s.text.toLowerCase().includes(searchQuery.toLowerCase())
  );

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (tenantRef.current && !tenantRef.current.contains(e.target as Node)) {
        setTenantOpen(false);
      }
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setSearchFocused(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleSearchSelect = (section: ActiveSection) => {
    setActiveSection(section);
    setSearchFocused(false);
    setSearchQuery("");
  };

  return (
    <header className="flex h-16 items-center justify-between border-b border-navy-100 bg-white px-6">
      <div className="relative flex-1 max-w-xl" ref={searchRef}>
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-navy-400" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onFocus={() => setSearchFocused(true)}
          placeholder="Ask Phoenix anything..."
          className="h-10 w-full rounded-lg border border-navy-200 bg-navy-50 pl-10 pr-4 text-sm text-navy-900 placeholder-navy-400 transition-all focus:border-phoenix-300 focus:bg-white focus:outline-none focus:ring-2 focus:ring-phoenix-100"
        />
        {searchFocused && (
          <div className="absolute top-full left-0 z-50 mt-1 w-full rounded-lg border border-navy-200 bg-white py-1 shadow-lg">
            <p className="px-3 py-1.5 text-xs font-medium text-navy-400">
              Quick navigation
            </p>
            {filteredSuggestions.map((s) => (
              <button
                key={s.text}
                onClick={() => handleSearchSelect(s.section)}
                className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-navy-700 hover:bg-navy-50"
              >
                <Search className="h-3.5 w-3.5 text-navy-400" />
                {s.text}
              </button>
            ))}
            {searchQuery && filteredSuggestions.length === 0 && (
              <p className="px-3 py-2 text-sm text-navy-400">
                Press Enter to ask the agent
              </p>
            )}
          </div>
        )}
      </div>

      <div className="flex items-center gap-3 ml-4">
        <div className="flex items-center gap-1.5" title={connected ? "Connected" : "Disconnected"}>
          {connected ? (
            <Wifi className="h-4 w-4 text-green-500" />
          ) : (
            <WifiOff className="h-4 w-4 text-navy-300" />
          )}
          <span className="text-xs text-navy-400">{connected ? "Live" : "Offline"}</span>
        </div>

        <button className="relative rounded-lg p-2 text-navy-400 hover:bg-navy-50 hover:text-navy-600 transition-colors">
          <Bell className="h-5 w-5" />
          <span className="absolute -right-0.5 -top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-phoenix-500 text-[10px] font-bold text-white">
            3
          </span>
        </button>

        <div className="h-6 w-px bg-navy-200" />

        <div className="relative" ref={tenantRef}>
          <button
            onClick={() => setTenantOpen(!tenantOpen)}
            className="flex items-center gap-2 rounded-lg px-2 py-1.5 transition-colors hover:bg-navy-50"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-navy-600 text-xs font-bold text-white">
              {current.initial}
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-navy-900">{current.name}</p>
              <p className="text-[10px] text-navy-400">{current.id}</p>
            </div>
            <ChevronDown className={cn("h-4 w-4 text-navy-400 transition-transform", tenantOpen && "rotate-180")} />
          </button>

          {tenantOpen && (
            <div className="absolute right-0 top-full z-50 mt-1 w-64 rounded-lg border border-navy-200 bg-white py-1 shadow-lg">
              <p className="px-3 py-1.5 text-xs font-medium text-navy-400">Switch tenant</p>
              {TENANTS.map((t) => (
                <button
                  key={t.id}
                  onClick={() => {
                    setTenantId(t.id);
                    setTenantOpen(false);
                  }}
                  className={cn(
                    "flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-navy-50",
                    t.id === tenantId && "bg-phoenix-50"
                  )}
                >
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-navy-600 text-xs font-bold text-white">
                    {t.initial}
                  </div>
                  <div className="flex-1">
                    <p className="text-sm font-medium text-navy-900">{t.name}</p>
                    <p className="text-[10px] text-navy-400">{t.id}</p>
                  </div>
                  {t.id === tenantId && <Check className="h-4 w-4 text-phoenix-600" />}
                </button>
              ))}
              <div className="border-t border-navy-100 mt-1 pt-1">
                <button className="flex w-full items-center gap-2 px-3 py-2 text-sm text-navy-500 hover:bg-navy-50">
                  <Building2 className="h-4 w-4" />
                  Manage tenants
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
