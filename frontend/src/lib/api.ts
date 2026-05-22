import type { AgentChatResponse } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("phoenix_token") : null;
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json();
}

export async function agentChat(
  message: string,
  tenantId: string,
  maxExperts = 2,
  sessionId?: string,
  forceExpert?: string
): Promise<AgentChatResponse> {
  return apiFetch<AgentChatResponse>("/api/v1/agents/chat", {
    method: "POST",
    body: JSON.stringify({
      tenant_id: tenantId,
      message,
      max_experts: maxExperts,
      session_id: sessionId,
      force_expert: forceExpert,
    }),
  });
}

export async function listAgents(): Promise<{ experts: Record<string, unknown>; total: number }> {
  return apiFetch("/api/v1/agents");
}

export async function recallMemory(query: string, sessionId?: string, limit = 5) {
  const params = new URLSearchParams({ query, limit: String(limit) });
  if (sessionId) params.set("session_id", sessionId);
  return apiFetch<{ memories: unknown[]; total: number }>(`/api/v1/memory/recall?${params}`);
}

export async function getSystemStats() {
  return apiFetch<Record<string, unknown>>("/api/v1/system/stats");
}

export async function getExpertStats(expertName: string) {
  return apiFetch<Record<string, unknown>>(`/api/v1/agents/${expertName}/stats`);
}

export async function healthCheck(): Promise<{ status: string }> {
  return apiFetch("/api/v1/health");
}
