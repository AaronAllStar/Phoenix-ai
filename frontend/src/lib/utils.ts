import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(n: number, decimals = 1): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(decimals)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(decimals)}K`;
  return n.toFixed(decimals);
}

export function formatLatency(ms: number): string {
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)}s`;
  return `${Math.round(ms)}ms`;
}

export function getExpertColor(name: string): string {
  const colors: Record<string, string> = {
    executive_assistant: "#6366f1",
    logistics: "#f59e0b",
    data_analysis: "#10b981",
    risk_compliance: "#ef4444",
    strategic_planning: "#8b5cf6",
  };
  return colors[name] || "#627d98";
}

export function getExpertLabel(name: string): string {
  const labels: Record<string, string> = {
    executive_assistant: "Executive Assistant",
    logistics: "Logistics & Supply Chain",
    data_analysis: "Data Analysis",
    risk_compliance: "Risk & Compliance",
    strategic_planning: "Strategic Planning",
  };
  return labels[name] || name;
}

export function getRiskColor(level: string): string {
  const colors: Record<string, string> = {
    low: "#10b981",
    medium: "#f59e0b",
    high: "#ef4444",
    critical: "#7f1d1d",
  };
  return colors[level] || "#627d98";
}

export function getShipmentStatusColor(status: string): string {
  const colors: Record<string, string> = {
    pending: "#627d98",
    in_transit: "#3b82f6",
    delivered: "#10b981",
    delayed: "#ef4444",
  };
  return colors[status] || "#627d98";
}
