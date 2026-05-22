import { cn, getExpertColor, getExpertLabel } from "@/lib/utils";
import { Bot, User } from "lucide-react";

interface AgentBubbleProps {
  role: "user" | "assistant" | "system";
  expertName?: string;
  content: string;
  confidence?: number;
  latencyMs?: number;
  className?: string;
}

export function AgentBubble({ role, expertName, content, confidence, latencyMs, className }: AgentBubbleProps) {
  const isUser = role === "user";

  return (
    <div className={cn("flex gap-3", isUser && "flex-row-reverse", className)}>
      <div
        className={cn(
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-full",
          isUser ? "bg-navy-600 text-white" : "bg-phoenix-100 text-phoenix-700"
        )}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      <div
        className={cn(
          "max-w-[80%] rounded-2xl px-4 py-3",
          isUser ? "bg-navy-600 text-white rounded-tr-sm" : "bg-navy-50 text-navy-900 rounded-tl-sm"
        )}
      >
        {expertName && !isUser && (
          <div className="mb-1 flex items-center gap-2">
            <span
              className="inline-block h-2 w-2 rounded-full"
              style={{ backgroundColor: getExpertColor(expertName) }}
            />
            <span className="text-xs font-medium text-navy-500">
              {getExpertLabel(expertName)}
            </span>
            {confidence !== undefined && (
              <span className="text-xs text-navy-400">{Math.round(confidence * 100)}%</span>
            )}
          </div>
        )}
        <p className="whitespace-pre-wrap text-sm leading-relaxed">{content}</p>
        {latencyMs !== undefined && (
          <p className="mt-1 text-xs text-navy-400">{Math.round(latencyMs)}ms</p>
        )}
      </div>
    </div>
  );
}
