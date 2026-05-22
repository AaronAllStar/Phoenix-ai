"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { AgentBubble } from "@/components/ui/AgentBubble";
import { useAgentChat } from "@/hooks/useAgentChat";
import { Target, Send, Loader2, Play, XCircle } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis } from "recharts";

const MOCK_SCENARIOS = [
  { name: "Expand to LATAM", roi: 24, revenue: 1200000, cost: 450000, risk: "medium", recommendation: "Proceed with phased rollout starting Colombia" },
  { name: "Acquire LogiTrans", roi: 18, revenue: 800000, cost: 2200000, risk: "high", recommendation: "Due diligence required — synergy potential high" },
  { name: "Automate Warehouse", roi: 35, revenue: 600000, cost: 300000, risk: "low", recommendation: "Strong ROI — prioritize Q3 implementation" },
  { name: "New Product Line", roi: 42, revenue: 2100000, cost: 800000, risk: "medium", recommendation: "Market research validates demand" },
];

const RADAR_DATA = [
  { metric: "Revenue", value: 85 },
  { metric: "Growth", value: 72 },
  { metric: "Efficiency", value: 90 },
  { metric: "Risk", value: 45 },
  { metric: "Market Share", value: 60 },
  { metric: "Innovation", value: 78 },
];

export function StrategySimulator() {
  const { messages, loading, error, send, clear } = useAgentChat({
    section: "strategy",
    maxExperts: 2,
  });
  const [input, setInput] = useState("");
  const [selectedScenario, setSelectedScenario] = useState<string | null>(null);

  const handleSend = async (msg?: string) => {
    const text = msg || input.trim();
    if (!text) return;
    setInput("");
    await send(text);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Strategy Simulator</h1>
        <p className="text-sm text-navy-500">What-if analysis and scenario planning — powered by Strategic Planning Agent</p>
      </div>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Target className="h-5 w-5 text-purple-600" />
                Scenario Analysis
              </CardTitle>
              <button onClick={() => handleSend("Analyze the top 3 strategic scenarios for the next fiscal year")} className="flex items-center gap-1 rounded-lg bg-purple-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-purple-700">
                <Play className="h-3 w-3" /> Run Analysis
              </button>
            </CardHeader>
            <div className="grid grid-cols-2 gap-4">
              {MOCK_SCENARIOS.map((s) => (
                <div
                  key={s.name}
                  onClick={() => setSelectedScenario(s.name === selectedScenario ? null : s.name)}
                  className={`cursor-pointer rounded-lg border p-4 transition-all ${
                    selectedScenario === s.name ? "border-purple-300 bg-purple-50 shadow-md" : "border-navy-100 hover:border-navy-200"
                  }`}
                >
                  <div className="flex items-start justify-between">
                    <h4 className="text-sm font-semibold text-navy-900">{s.name}</h4>
                    <Badge variant={s.risk === "low" ? "success" : s.risk === "medium" ? "warning" : "danger"} size="sm">{s.risk} risk</Badge>
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                    <div>
                      <p className="text-xs text-navy-400">ROI</p>
                      <p className="text-lg font-bold text-green-600">{s.roi}%</p>
                    </div>
                    <div>
                      <p className="text-xs text-navy-400">Revenue</p>
                      <p className="text-sm font-semibold text-navy-900">${(s.revenue / 1000000).toFixed(1)}M</p>
                    </div>
                    <div>
                      <p className="text-xs text-navy-400">Cost</p>
                      <p className="text-sm font-semibold text-navy-900">${(s.cost / 1000000).toFixed(1)}M</p>
                    </div>
                  </div>
                  <p className="mt-2 text-xs text-navy-500">{s.recommendation}</p>
                </div>
              ))}
            </div>
          </Card>

          <div className="grid grid-cols-2 gap-4">
            <Card>
              <CardHeader><CardTitle className="text-sm">ROI Comparison</CardTitle></CardHeader>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={MOCK_SCENARIOS}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="roi" fill="#8b5cf6" radius={[4, 4, 0, 0]} name="ROI %" />
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <Card>
              <CardHeader><CardTitle className="text-sm">Business Health Radar</CardTitle></CardHeader>
              <ResponsiveContainer width="100%" height={220}>
                <RadarChart data={RADAR_DATA}>
                  <PolarGrid stroke="#d9e2ec" />
                  <PolarAngleAxis dataKey="metric" tick={{ fontSize: 10 }} />
                  <PolarRadiusAxis tick={{ fontSize: 10 }} />
                  <Radar dataKey="value" stroke="#8b5cf6" fill="#8b5cf6" fillOpacity={0.2} />
                </RadarChart>
              </ResponsiveContainer>
            </Card>
          </div>
        </div>

        <div>
          <Card className="flex h-[600px] flex-col">
            <CardHeader>
              <CardTitle>Strategy Agent</CardTitle>
              <Badge variant="info">Strategy</Badge>
            </CardHeader>
            <div className="flex-1 space-y-3 overflow-y-auto">
              {messages.length === 0 && (
                <div className="flex h-full items-center justify-center text-navy-400">
                  <div className="text-center">
                    <Target className="mx-auto mb-2 h-8 w-8" />
                    <p className="text-sm">Explore strategic scenarios</p>
                    <p className="mt-1 text-xs">Try: "Should we expand to LATAM?"</p>
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <AgentBubble key={i} role={msg.role} expertName={msg.response?.experts_selected[0]} content={msg.content} />
              ))}
              {loading && (
                <div className="flex items-center gap-2 text-navy-400">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm">Simulating scenarios...</span>
                </div>
              )}
              {error && (
                <div className="flex items-center gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                  <XCircle className="h-4 w-4" />
                  {error}
                </div>
              )}
            </div>
            <div className="mt-3 flex gap-2 border-t border-navy-100 pt-3">
              <input value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => e.key === "Enter" && handleSend()} placeholder="Ask about strategy..." disabled={loading} className="flex-1 rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-purple-300 focus:outline-none" />
              <button onClick={() => handleSend()} disabled={loading} className="rounded-lg bg-purple-600 px-3 py-2 text-white hover:bg-purple-700 disabled:opacity-50"><Send className="h-4 w-4" /></button>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
