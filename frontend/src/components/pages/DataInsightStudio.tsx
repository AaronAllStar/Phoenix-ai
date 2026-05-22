"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { AgentBubble } from "@/components/ui/AgentBubble";
import { useAgentChat } from "@/hooks/useAgentChat";
import {
  BarChart3,
  Send,
  Loader2,
  Download,
  Sparkles,
  TrendingUp,
  AlertTriangle,
  XCircle,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
} from "recharts";

const MOCK_BAR_DATA = [
  { month: "Jan", revenue: 4200, costs: 3100 },
  { month: "Feb", revenue: 4800, costs: 3200 },
  { month: "Mar", revenue: 5100, costs: 3400 },
  { month: "Apr", revenue: 4900, costs: 3300 },
  { month: "May", revenue: 5600, costs: 3500 },
  { month: "Jun", revenue: 6200, costs: 3700 },
];

const MOCK_LINE_DATA = [
  { week: "W1", demand: 320, forecast: 310 },
  { week: "W2", demand: 345, forecast: 340 },
  { week: "W3", demand: 390, forecast: 370 },
  { week: "W4", demand: 410, forecast: 400 },
  { week: "W5", demand: 450, forecast: 430 },
  { week: "W6", demand: 480, forecast: 460 },
  { week: "W7", demand: 520, forecast: 490 },
  { week: "W8", demand: 540, forecast: 520 },
];

const MOCK_PIE_DATA = [
  { name: "Electronics", value: 35 },
  { name: "Energy", value: 25 },
  { name: "Cables", value: 20 },
  { name: "Components", value: 15 },
  { name: "Other", value: 5 },
];

const COLORS = ["#6366f1", "#10b981", "#f59e0b", "#ef4444", "#627d98"];

const ANOMALIES = [
  { metric: "SKU-4215 Demand", value: "+47%", expected: "+12%", severity: "high" },
  { metric: "Warehouse B Throughput", value: "-23%", expected: "+5%", severity: "medium" },
  { metric: "Return Rate", value: "8.2%", expected: "3.1%", severity: "high" },
];

const QUICK_QUERIES = [
  "Show me revenue trends for the last 6 months",
  "Which products have the highest anomaly score?",
  "Forecast demand for Q3 by category",
  "Compare warehouse performance metrics",
];

export function DataInsightStudio() {
  const { messages, loading, error, send, clear } = useAgentChat({
    section: "data",
    maxExperts: 2,
  });
  const [input, setInput] = useState("");

  const handleSend = async (msg?: string) => {
    const text = msg || input.trim();
    if (!text) return;
    setInput("");
    await send(text);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Data Insight Studio</h1>
          <p className="text-sm text-navy-500">Explore data through natural language — powered by Data Analysis Agent</p>
        </div>
        <button className="flex items-center gap-2 rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-600 hover:bg-navy-50">
          <Download className="h-4 w-4" />
          Export Report
        </button>
      </div>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2 space-y-6">
          <div className="grid grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Revenue vs Costs</CardTitle>
              </CardHeader>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={MOCK_BAR_DATA}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
                  <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="revenue" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="costs" fill="#d9e2ec" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Demand Forecast</CardTitle>
              </CardHeader>
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={MOCK_LINE_DATA}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#d9e2ec" />
                  <XAxis dataKey="week" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="demand" stroke="#ef4444" strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="forecast" stroke="#10b981" strokeWidth={2} strokeDasharray="5 5" dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </Card>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <Card className="col-span-1">
              <CardHeader>
                <CardTitle className="text-sm">Category Distribution</CardTitle>
              </CardHeader>
              <ResponsiveContainer width="100%" height={180}>
                <PieChart>
                  <Pie data={MOCK_PIE_DATA} cx="50%" cy="50%" outerRadius={70} dataKey="value" label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`} labelLine={false} fontSize={10}>
                    {MOCK_PIE_DATA.map((_, i) => <Cell key={i} fill={COLORS[i]} />)}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </Card>

            <Card className="col-span-2">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <AlertTriangle className="h-4 w-4 text-amber-500" />
                  Detected Anomalies
                </CardTitle>
              </CardHeader>
              <div className="space-y-3">
                {ANOMALIES.map((a, i) => (
                  <div key={i} className="flex items-center justify-between rounded-lg border border-navy-100 p-3">
                    <div>
                      <p className="text-sm font-medium text-navy-900">{a.metric}</p>
                      <p className="text-xs text-navy-400">Expected: {a.expected}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-sm font-semibold text-red-600">{a.value}</span>
                      <Badge variant={a.severity === "high" ? "danger" : "warning"} size="sm">{a.severity}</Badge>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-purple-600" />
                Quick Queries
              </CardTitle>
            </CardHeader>
            <div className="flex flex-wrap gap-2">
              {QUICK_QUERIES.map((q) => (
                <button
                  key={q}
                  onClick={() => handleSend(q)}
                  className="rounded-full border border-navy-200 px-3 py-1.5 text-xs text-navy-600 hover:border-purple-300 hover:bg-purple-50 hover:text-purple-700"
                >
                  {q}
                </button>
              ))}
            </div>
          </Card>
        </div>

        <div>
          <Card className="flex h-[600px] flex-col">
            <CardHeader>
              <CardTitle>Data Analysis Agent</CardTitle>
              <Badge variant="success">Data</Badge>
            </CardHeader>
            <div className="flex-1 space-y-3 overflow-y-auto">
              {messages.length === 0 && (
                <div className="flex h-full items-center justify-center text-navy-400">
                  <div className="text-center">
                    <BarChart3 className="mx-auto mb-2 h-8 w-8" />
                    <p className="text-sm">Ask questions about your data</p>
                    <p className="mt-1 text-xs">Natural language → Charts & Insights</p>
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <AgentBubble key={i} role={msg.role} expertName={msg.response?.experts_selected[0]} content={msg.content} />
              ))}
              {loading && (
                <div className="flex items-center gap-2 text-navy-400">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm">Analyzing data...</span>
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
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSend()}
                placeholder="Ask about your data..."
                disabled={loading}
                className="flex-1 rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-purple-300 focus:outline-none"
              />
              <button onClick={() => handleSend()} disabled={loading} className="rounded-lg bg-purple-600 px-3 py-2 text-white hover:bg-purple-700 disabled:opacity-50">
                <Send className="h-4 w-4" />
              </button>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
