"use client";

import { useState, useRef, useCallback, useEffect } from "react";
import { agentChat } from "@/lib/api";
import { useAppStore } from "@/stores/app";
import type { ChatMessage, AgentChatResponse } from "@/types";

interface UseAgentChatOptions {
  section: string;
  maxExperts?: number;
  forceExpert?: string;
  onResponse?: (response: AgentChatResponse) => void;
}

interface UseAgentChatReturn {
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  send: (message: string) => Promise<void>;
  clear: () => void;
  lastResponse: AgentChatResponse | null;
}

export function useAgentChat({
  section,
  maxExperts = 2,
  forceExpert,
  onResponse,
}: UseAgentChatOptions): UseAgentChatReturn {
  const { tenantId, sessionId, addChatMessage, clearChat, chatMessages } = useAppStore();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResponse, setLastResponse] = useState<AgentChatResponse | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const messages = chatMessages[section] || [];

  const send = useCallback(
    async (message: string) => {
      if (!message.trim() || loading) return;

      const userMsg: ChatMessage = {
        role: "user",
        content: message.trim(),
        timestamp: Date.now(),
      };
      addChatMessage(section, userMsg);
      setLoading(true);
      setError(null);

      try {
        const response = await agentChat(
          message.trim(),
          tenantId,
          maxExperts,
          sessionId,
          forceExpert
        );

        const assistantMsg: ChatMessage = {
          role: "assistant",
          content: response.response,
          response,
          timestamp: Date.now(),
        };
        addChatMessage(section, assistantMsg);
        setLastResponse(response);
        onResponse?.(response);
      } catch (err) {
        const errorMsg = err instanceof Error ? err.message : "Unknown error";
        setError(errorMsg);
        const errorChat: ChatMessage = {
          role: "assistant",
          content: `Error: ${errorMsg}`,
          timestamp: Date.now(),
        };
        addChatMessage(section, errorChat);
      } finally {
        setLoading(false);
      }
    },
    [tenantId, sessionId, section, maxExperts, forceExpert, loading, addChatMessage, onResponse]
  );

  const clear = useCallback(() => {
    clearChat(section);
    setError(null);
    setLastResponse(null);
  }, [section, clearChat]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  return { messages, loading, error, send, clear, lastResponse };
}
