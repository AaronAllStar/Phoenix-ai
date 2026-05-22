import { create } from "zustand";
import type { ActiveSection, ChatMessage, DashboardEvent, AgentFlow } from "@/types";

interface AppState {
  tenantId: string;
  sessionId: string;
  sidebarOpen: boolean;
  activeSection: ActiveSection;
  chatMessages: Record<string, ChatMessage[]>;
  dashboardEvents: DashboardEvent[];
  savedFlows: AgentFlow[];
  connected: boolean;

  setTenantId: (id: string) => void;
  setSessionId: (id: string) => void;
  toggleSidebar: () => void;
  setActiveSection: (section: ActiveSection) => void;
  addChatMessage: (section: string, message: ChatMessage) => void;
  clearChat: (section: string) => void;
  addDashboardEvent: (event: DashboardEvent) => void;
  saveFlow: (flow: AgentFlow) => void;
  setConnected: (connected: boolean) => void;
}

export const useAppStore = create<AppState>((set) => ({
  tenantId: "demo-acme",
  sessionId: `sess_${Date.now()}`,
  sidebarOpen: true,
  activeSection: "cockpit",
  chatMessages: {},
  dashboardEvents: [],
  savedFlows: [],
  connected: false,

  setTenantId: (id) => set({ tenantId: id }),
  setSessionId: (id) => set({ sessionId: id }),
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  setActiveSection: (section) => set({ activeSection: section }),

  addChatMessage: (section, message) =>
    set((s) => ({
      chatMessages: {
        ...s.chatMessages,
        [section]: [...(s.chatMessages[section] || []), message],
      },
    })),

  clearChat: (section) =>
    set((s) => ({
      chatMessages: { ...s.chatMessages, [section]: [] },
    })),

  addDashboardEvent: (event) =>
    set((s) => ({
      dashboardEvents: [event, ...s.dashboardEvents].slice(0, 200),
    })),

  saveFlow: (flow) =>
    set((s) => ({
      savedFlows: [...s.savedFlows.filter((f) => f.id !== flow.id), flow],
    })),

  setConnected: (connected) => set({ connected }),
}));
