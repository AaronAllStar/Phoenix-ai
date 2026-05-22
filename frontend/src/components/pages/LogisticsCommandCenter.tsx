"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle } from "@/components/ui/Card";
import { Metric } from "@/components/ui/Metric";
import { Badge } from "@/components/ui/Badge";
import { AgentBubble } from "@/components/ui/AgentBubble";
import { useAgentChat } from "@/hooks/useAgentChat";
import {
  Package,
  Truck,
  MapPin,
  TrendingDown,
  Send,
  Loader2,
  BarChart3,
  ArrowUpRight,
  ArrowDownRight,
  XCircle,
} from "lucide-react";

const MOCK_INVENTORY = [
  { sku: "SKU-4215", name: "Componente Electrónico A", stock: 150, reorder: 200, warehouse: "Central", trend: "down" as const },
  { sku: "SKU-7823", name: "Batería Litio 48V", stock: 340, reorder: 150, warehouse: "Norte", trend: "up" as const },
  { sku: "SKU-1042", name: "Panel Solar 300W", stock: 89, reorder: 100, warehouse: "Central", trend: "down" as const },
  { sku: "SKU-5567", name: "Inversor Trifásico", stock: 210, reorder: 80, warehouse: "Sur", trend: "stable" as const },
  { sku: "SKU-3391", name: "Cable Subterráneo 12kV", stock: 1200, reorder: 500, warehouse: "Central", trend: "up" as const },
];

const MOCK_SHIPMENTS = [
  { id: "SHP-8834", origin: "Bogotá", destination: "Medellín", status: "in_transit" as const, eta: "2h 15m", carrier: "LogiTrans" },
  { id: "SHP-8835", origin: "Central", destination: "Cali", status: "delayed" as const, eta: "5h 30m", carrier: "CargoMax" },
  { id: "SHP-8836", origin: "Norte", destination: "Barranquilla", status: "delivered" as const, eta: "—", carrier: "RapidEnv" },
  { id: "SHP-8837", origin: "Central", destination: "Bucaramanga", status: "pending" as const, eta: "8h 00m", carrier: "LogiTrans" },
];

export function LogisticsCommandCenter() {
  const { messages, loading, error, send, clear } = useAgentChat({
    section: "logistics",
    maxExperts: 3,
  });
  const [input, setInput] = useState("");

  const handleSend = async () => {
    if (!input.trim()) return;
    const msg = input;
    setInput("");
    await send(msg);
  };

  const belowReorder = MOCK_INVENTORY.filter((i) => i.stock < i.reorder).length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">Logistics Command Center</h1>
        <p className="text-sm text-navy-500">Real-time supply chain visibility — powered by Logistics Agent</p>
      </div>

      <div className="grid grid-cols-4 gap-4">
        <Card><Metric label="Total SKUs" value="2,847" change={3} icon={<Package className="h-5 w-5" />} /></Card>
        <Card><Metric label="Below Reorder" value={belowReorder} change={-12} icon={<TrendingDown className="h-5 w-5 text-red-500" />} /></Card>
        <Card><Metric label="Active Shipments" value={MOCK_SHIPMENTS.filter((s) => s.status === "in_transit").length} icon={<Truck className="h-5 w-5" />} /></Card>
        <Card><Metric label="On-Time Delivery" value="94.2%" change={2.1} icon={<MapPin className="h-5 w-5" />} /></Card>
      </div>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Package className="h-5 w-5 text-amber-600" />
                Inventory Status
              </CardTitle>
              <Badge variant={belowReorder > 0 ? "danger" : "success"}>
                {belowReorder} below reorder
              </Badge>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-navy-100 text-left">
                    <th className="pb-2 font-medium text-navy-500">SKU</th>
                    <th className="pb-2 font-medium text-navy-500">Product</th>
                    <th className="pb-2 font-medium text-navy-500">Stock</th>
                    <th className="pb-2 font-medium text-navy-500">Reorder</th>
                    <th className="pb-2 font-medium text-navy-500">Status</th>
                    <th className="pb-2 font-medium text-navy-500">Trend</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-navy-50">
                  {MOCK_INVENTORY.map((item) => (
                    <tr key={item.sku} className="hover:bg-navy-50">
                      <td className="py-2.5 font-mono text-xs text-navy-600">{item.sku}</td>
                      <td className="py-2.5 text-navy-900">{item.name}</td>
                      <td className="py-2.5 font-semibold text-navy-900">{item.stock}</td>
                      <td className="py-2.5 text-navy-500">{item.reorder}</td>
                      <td className="py-2.5">
                        <Badge variant={item.stock < item.reorder ? "danger" : "success"} size="sm">
                          {item.stock < item.reorder ? "Low" : "OK"}
                        </Badge>
                      </td>
                      <td className="py-2.5">
                        {item.trend === "up" ? (
                          <ArrowUpRight className="h-4 w-4 text-green-600" />
                        ) : item.trend === "down" ? (
                          <ArrowDownRight className="h-4 w-4 text-red-600" />
                        ) : (
                          <span className="text-navy-400">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Truck className="h-5 w-5 text-blue-600" />
                Active Shipments
              </CardTitle>
            </CardHeader>
            <div className="space-y-3">
              {MOCK_SHIPMENTS.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded-lg border border-navy-100 p-3 hover:bg-navy-50">
                  <div className="flex items-center gap-4">
                    <div>
                      <p className="font-mono text-xs text-navy-500">{s.id}</p>
                      <p className="text-sm font-medium text-navy-900">{s.origin} → {s.destination}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-4">
                    <span className="text-xs text-navy-500">{s.carrier}</span>
                    <span className="text-xs font-medium text-navy-600">ETA: {s.eta}</span>
                    <Badge
                      variant={s.status === "delivered" ? "success" : s.status === "delayed" ? "danger" : s.status === "in_transit" ? "info" : "default"}
                      size="sm"
                    >
                      {s.status.replace("_", " ")}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <BarChart3 className="h-5 w-5 text-green-600" />
                Supply Chain KPIs
              </CardTitle>
            </CardHeader>
            <div className="grid grid-cols-3 gap-4">
              {[
                { label: "Fill Rate", value: "96.8%", target: "95%", status: "good" },
                { label: "Inventory Turnover", value: "8.2x", target: "7x", status: "good" },
                { label: "Order Cycle Time", value: "2.4 days", target: "3 days", status: "good" },
                { label: "Stockout Rate", value: "1.2%", target: "<2%", status: "good" },
                { label: "Carrying Cost", value: "18.5%", target: "<20%", status: "good" },
                { label: "Perfect Order Rate", value: "91.3%", target: "95%", status: "warning" },
              ].map((kpi) => (
                <div key={kpi.label} className="rounded-lg border border-navy-100 p-3">
                  <p className="text-xs text-navy-500">{kpi.label}</p>
                  <p className="text-lg font-bold text-navy-900">{kpi.value}</p>
                  <p className="text-xs text-navy-400">Target: {kpi.target}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>

        <div>
          <Card className="flex h-[600px] flex-col">
            <CardHeader>
              <CardTitle>Logistics Agent</CardTitle>
              <Badge variant="warning">Logistics</Badge>
            </CardHeader>
            <div className="flex-1 space-y-3 overflow-y-auto">
              {messages.length === 0 && (
                <div className="flex h-full items-center justify-center text-navy-400">
                  <div className="text-center">
                    <Truck className="mx-auto mb-2 h-8 w-8" />
                    <p className="text-sm">Ask about inventory, routes, or shipments</p>
                    <p className="mt-1 text-xs">Try: "What SKUs need reorder?"</p>
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <AgentBubble key={i} role={msg.role} expertName={msg.response?.experts_selected[0]} content={msg.content} />
              ))}
              {loading && (
                <div className="flex items-center gap-2 text-navy-400">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm">Analyzing supply chain...</span>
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
                placeholder="Ask logistics..."
                disabled={loading}
                className="flex-1 rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-phoenix-300 focus:outline-none"
              />
              <button onClick={handleSend} disabled={loading} className="rounded-lg bg-amber-600 px-3 py-2 text-white hover:bg-amber-700 disabled:opacity-50">
                <Send className="h-4 w-4" />
              </button>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
