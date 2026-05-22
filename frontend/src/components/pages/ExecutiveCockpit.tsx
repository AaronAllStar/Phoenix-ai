"use client";

import { useRef, useEffect, useState } from "react";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Metric } from "@/components/ui/Metric";
import { Badge } from "@/components/ui/Badge";
import { AgentBubble } from "@/components/ui/AgentBubble";
import { ScoreBar } from "@/components/ui/ScoreBar";
import { Skeleton, CardSkeleton } from "@/components/ui/Skeleton";
import { useAgentChat } from "@/hooks/useAgentChat";
import { formatLatency } from "@/lib/utils";
import { useAppStore } from "@/stores/app";
import type { Meeting, Alert } from "@/types";
import {
  Calendar,
  Mail,
  AlertTriangle,
  Send,
  Clock,
  CheckCircle2,
  TrendingUp,
  MessageSquare,
  Loader2,
  RefreshCw,
  XCircle,
} from "lucide-react";

const MOCK_MEETINGS: Meeting[] = [
  { time: "09:00", title: "Q3 Supply Chain Review", attendees: 5, priority: "high" },
  { time: "11:30", title: "Board Prep — Financial Summary", attendees: 3, priority: "high" },
  { time: "14:00", title: "Vendor Negotiation — LogiTrans", attendees: 4, priority: "medium" },
  { time: "16:00", title: "Weekly Leadership Standup", attendees: 8, priority: "normal" },
];

const MOCK_ALERTS: Alert[] = [
  { type: "logistics", message: "SKU-4215 below reorder point", severity: "high" },
  { type: "risk", message: "Unusual transaction pattern detected — TX-98234", severity: "critical" },
  { type: "data", message: "Q3 demand forecast updated (+35%)", severity: "info" },
];

export function ExecutiveCockpit() {
  const { connected } = useAppStore();
  const { messages, loading, error, send, clear, lastResponse } = useAgentChat({
    section: "cockpit",
    maxExperts: 2,
  });
  const [input, setInput] = useState("");
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim()) return;
    const msg = input;
    setInput("");
    await send(msg);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Executive Cockpit</h1>
          <p className="text-sm text-navy-500">Your daily command center — powered by Executive Assistant Agent</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={connected ? "success" : "warning"} size="md">
            <Clock className="mr-1 h-3 w-3" />
            {connected ? "Live sync" : "Reconnecting..."}
          </Badge>
        </div>
      </div>

      <div className="grid grid-cols-4 gap-4">
        <Card><Metric label="Active Tasks" value={12} change={-8} icon={<CheckCircle2 className="h-5 w-5" />} /></Card>
        <Card><Metric label="Meetings Today" value={4} icon={<Calendar className="h-5 w-5" />} /></Card>
        <Card><Metric label="Unread Emails" value={23} change={15} icon={<Mail className="h-5 w-5" />} /></Card>
        <Card><Metric label="Active Alerts" value={3} change={50} icon={<AlertTriangle className="h-5 w-5" />} /></Card>
      </div>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2 space-y-6">
          <Card className="flex h-[480px] flex-col">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <MessageSquare className="h-5 w-5 text-phoenix-600" />
                Agent Chat
              </CardTitle>
              <div className="flex items-center gap-2">
                <Badge variant="default">Executive Assistant</Badge>
                {messages.length > 0 && (
                  <button onClick={clear} className="rounded p-1 text-navy-400 hover:bg-navy-50 hover:text-navy-600" title="Clear chat">
                    <RefreshCw className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </CardHeader>

            <div className="flex-1 space-y-4 overflow-y-auto pr-2">
              {messages.length === 0 && !loading && (
                <div className="flex h-full items-center justify-center text-navy-400">
                  <div className="text-center">
                    <MessageSquare className="mx-auto mb-2 h-8 w-8" />
                    <p className="text-sm">Ask your Executive Assistant anything</p>
                    <p className="mt-1 text-xs">Try: &quot;Summarize today&apos;s priorities&quot;</p>
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <AgentBubble
                  key={i}
                  role={msg.role}
                  expertName={msg.response?.experts_selected[0]}
                  content={msg.content}
                  confidence={msg.response?.aggregation.expert_contributions[msg.response.experts_selected[0]]?.confidence}
                  latencyMs={msg.response?.latency_ms}
                />
              ))}
              {loading && (
                <div className="flex items-center gap-2 text-navy-400">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm">Thinking...</span>
                </div>
              )}
              {error && (
                <div className="flex items-center gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                  <XCircle className="h-4 w-4" />
                  {error}
                </div>
              )}
              <div ref={chatEndRef} />
            </div>

            <div className="mt-4 flex gap-2 border-t border-navy-100 pt-4">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && handleSend()}
                placeholder="Ask your Executive Assistant..."
                disabled={loading}
                className="flex-1 rounded-lg border border-navy-200 px-4 py-2.5 text-sm focus:border-phoenix-300 focus:outline-none focus:ring-2 focus:ring-phoenix-100 disabled:opacity-50"
              />
              <button
                onClick={handleSend}
                disabled={loading || !input.trim()}
                className="flex items-center gap-2 rounded-lg bg-phoenix-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-phoenix-700 disabled:opacity-50 transition-colors"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              </button>
            </div>
          </Card>

          {lastResponse && (
            <Card>
              <CardHeader>
                <CardTitle>Routing Decision</CardTitle>
                <span className="text-xs text-navy-400">{formatLatency(lastResponse.latency_ms)}</span>
              </CardHeader>
              <ScoreBar
                scores={lastResponse.expert_scores}
                selected={lastResponse.experts_selected}
              />
              <div className="mt-3 flex items-center gap-4 text-xs text-navy-500">
                <span>Strategy: {lastResponse.aggregation.strategy}</span>
                <span>Guards: {lastResponse.guardrails_applied.join(", ")}</span>
              </div>
            </Card>
          )}
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Calendar className="h-5 w-5 text-indigo-600" />
                Today's Schedule
              </CardTitle>
            </CardHeader>
            <div className="space-y-3">
              {MOCK_MEETINGS.map((m, i) => (
                <div key={i} className="flex items-start gap-3 rounded-lg p-2 hover:bg-navy-50 transition-colors">
                  <div className="w-12 shrink-0 text-sm font-mono font-medium text-navy-600">{m.time}</div>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-navy-900 truncate">{m.title}</p>
                    <p className="text-xs text-navy-400">{m.attendees} attendees</p>
                  </div>
                  <Badge variant={m.priority === "high" ? "danger" : m.priority === "medium" ? "warning" : "default"} size="sm">
                    {m.priority}
                  </Badge>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-amber-600" />
                Active Alerts
              </CardTitle>
            </CardHeader>
            <div className="space-y-3">
              {MOCK_ALERTS.map((a, i) => (
                <div key={i} className="rounded-lg border border-navy-100 p-3">
                  <div className="flex items-center gap-2">
                    <Badge variant={a.severity === "critical" ? "danger" : a.severity === "high" ? "warning" : "info"} size="sm">
                      {a.severity}
                    </Badge>
                    <span className="text-xs text-navy-400">{a.type}</span>
                  </div>
                  <p className="mt-1.5 text-sm text-navy-700">{a.message}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <TrendingUp className="h-5 w-5 text-green-600" />
                Quick Stats
              </CardTitle>
            </CardHeader>
            <div className="space-y-3">
              {[
                { label: "Pipeline Value", value: "$2.4M" },
                { label: "Win Rate (30d)", value: "34%" },
                { label: "Avg Response Time", value: "1.2s" },
                { label: "Agent Utilization", value: "78%" },
              ].map((s) => (
                <div key={s.label} className="flex justify-between text-sm">
                  <span className="text-navy-500">{s.label}</span>
                  <span className="font-semibold text-navy-900">{s.value}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
