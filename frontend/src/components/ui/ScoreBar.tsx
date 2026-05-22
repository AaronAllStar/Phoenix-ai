import { cn, getExpertColor, getExpertLabel } from "@/lib/utils";

interface ScoreBarProps {
  scores: Record<string, number>;
  selected: string[];
  className?: string;
}

export function ScoreBar({ scores, selected, className }: ScoreBarProps) {
  const sorted = Object.entries(scores).sort(([, a], [, b]) => b - a);

  return (
    <div className={cn("space-y-2", className)}>
      {sorted.map(([name, score]) => (
        <div key={name} className="flex items-center gap-3">
          <span className="w-28 shrink-0 text-xs font-medium text-navy-600 truncate">
            {getExpertLabel(name)}
          </span>
          <div className="relative h-3 flex-1 overflow-hidden rounded-full bg-navy-100">
            <div
              className={cn(
                "absolute inset-y-0 left-0 rounded-full transition-all duration-500",
                selected.includes(name) ? "opacity-100" : "opacity-40"
              )}
              style={{
                width: `${Math.max(score * 100, 2)}%`,
                backgroundColor: getExpertColor(name),
              }}
            />
          </div>
          <span className="w-12 text-right text-xs font-mono text-navy-500">
            {(score * 100).toFixed(1)}%
          </span>
        </div>
      ))}
    </div>
  );
}
