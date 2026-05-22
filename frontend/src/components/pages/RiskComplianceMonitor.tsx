"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Metric } from "@/components/ui/Metric";
import { Badge } from "@/components/ui/Badge";
import { AgentBubble } from "@/components/ui/AgentBubble";
import { useAgentChat } from "@/hooks/useAgentChat";
import { getRiskColor } from "@/lib/utils";
import { Shield, AlertTriangle, Send, Loader2, CheckCircle2, XCircle, Eye } from "lucide-react";

const MOCK_RISKS = [
  { id: "R-001", name: "Fraud Detection — TX-98234", level: "critical" as const, score: 92, trend: "up" as const, description: "Large transaction to new account in high-risk country" },
  { id: "R-002", name: "AML Compliance Gap", level: "high" as const, score: 78, trend: "stable" as const, description: "3 customers with incomplete KYC documentation" },
  { id: "R-003", name: "Operational Risk — Warehouse B", level: "medium" as const, score: 45, trend: "down" as const, description: "Throughput decline of 23% in past 30 days" },
  { id: "R-004", name: "Data Privacy — GDPR", level: "low" as const, score: 12, trend: "stable" as const, description: "All data processing agreements up to date" },
];

const COMPLIANCE_CHECKS = [
  { name: "KYC Verification", status: "pass" as const, lastCheck: "2 hours ago" },
  { name: "AML Screening", status: "pass" as const, lastCheck: "1 hour ago" },
  { name: "Sanctions List", status: "warning" as const, lastCheck: "30 min ago" },
  { name: "PEP Screening", status: "pass" as const, lastCheck: "1 hour ago" },
  { name: "Transaction Monitoring", status: "fail" as const, lastCheck: "5 min ago" },
  { name: "GDPR Compliance", status: "pass" as const, lastCheck: "24 hours ago" },
];

export function RiskComplianceMonitor() {
  const { messages, loading, error, send, clear } = useAgentChat({
    section: "risk",
    maxExperts: 2,
  });
  const [input, setInput] = useState("");

  const handleSend = async (msg?: string) => {
    const text = msg || input.trim();
    if (!text) return;
    setInput("");
    await send(text);
  };

  const criticalCount = MOCK_RISKS.filter((r) => r.level === "critical").length;
  const failedChecks = COMPLIANCE_CHECKS.filter((c) => c.status === "fail").length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Risk & Compliance Monitor</h1>
        <p className="text-sm text-navy-500">Real-time risk assessment — powered by Risk & Compliance Agent</p>
      </div>

      <div className="grid grid-cols-4 gap-4">
        <Card><Metric label="Risk Score" value="72" change={5} icon={<Shield className="h-5 w-5 text-red-500" />} /></Card>
        <Card><Metric label="Critical Alerts" value={criticalCount} icon={<AlertTriangle className="h-5 w-5 text-red-500" />} /></Card>
        <Card><Metric label="Compliance Rate" value="94.2%" change={-1.2} icon={<CheckCircle2 className="h-5 w-5" />} /></Card>
        <Card><Metric label="Failed Checks" value={failedChecks} icon={<XCircle className="h-5 w-5 text-red-500" />} /></Card>
      </div>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-red-600" />
                Risk Indicators
              </CardTitle>
            </CardHeader>
            <div className="space-y-3">
              {MOCK_RISKS.map((risk) => (
                <div key={risk.id} className="rounded-lg border border-navy-100 p-4 hover:bg-navy-50">
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs text-navy-400">{risk.id}</span>
                        <Badge variant={risk.level === "critical" ? "danger" : risk.level === "high" ? "warning" : risk.level === "medium" ? "info" : "success"} size="sm">
                          {risk.level}
                        </Badge>
                      </div>
                      <p className="mt-1 text-sm font-medium text-navy-900">{risk.name}</p>
                      <p className="mt-0.5 text-xs text-navy-500">{risk.description}</p>
                    </div>
                    <div className="text-right">
                      <div className="flex items-center gap-2">
                        <div className="h-2 w-24 rounded-full bg-navy-100">
                          <div className="h-full rounded-full" style={{ width: `${risk.score}%`, backgroundColor: getRiskColor(risk.level) }} />
                        </div>
                        <span className="font-mono text-sm font-bold" style={{ color: getRiskColor(risk.level) }}>{risk.score}</span>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Eye className="h-5 w-5 text-blue-600" />
                Compliance Status
              </CardTitle>
            </CardHeader>
            <div className="grid grid-cols-2 gap-3">
              {COMPLIANCE_CHECKS.map((check) => (
                <div key={check.name} className="flex items-center justify-between rounded-lg border border-navy-100 p-3">
                  <div className="flex items-center gap-2">
                    {check.status === "pass" ? (
                      <CheckCircle2 className="h-4 w-4 text-green-600" />
                    ) : check.status === "fail" ? (
                      <XCircle className="h-4 w-4 text-red-600" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                    )}
                    <span className="text-sm text-navy-900">{check.name}</span>
                  </div>
                  <span className="text-xs text-navy-400">{check.lastCheck}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>

        <div>
          <Card className="flex h-[600px] flex-col">
            <CardHeader>
              <CardTitle>Risk Agent</CardTitle>
              <Badge variant="danger">Risk</Badge>
            </CardHeader>
            <div className="flex-1 space-y-3 overflow-y-auto">
              {messages.length === 0 && (
                <div className="flex h-full items-center justify-center text-navy-400">
                  <div className="text-center">
                    <Shield className="mx-auto mb-2 h-8 w-8" />
                    <p className="text-sm">Ask about risks or compliance</p>
                    <p className="mt-1 text-xs">Try: "Evaluate fraud risk for TX-98234"</p>
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <AgentBubble key={i} role={msg.role} expertName={msg.response?.experts_selected[0]} content={msg.content} />
              ))}
              {loading && (
                <div className="flex items-center gap-2 text-navy-400">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm">Evaluating risk...</span>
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
              <input value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => e.key === "Enter" && handleSend()} placeholder="Ask about risk..." disabled={loading} className="flex-1 rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-red-300 focus:outline-none" />
              <button onClick={handleSend} disabled={loading} className="rounded-lg bg-red-600 px-3 py-2 text-white hover:bg-red-700 disabled:opacity-50"><Send className="h-4 w-4" /></button>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
