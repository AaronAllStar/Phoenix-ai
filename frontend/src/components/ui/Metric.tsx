import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, Minus } from "lucide-react";

interface MetricProps {
  label: string;
  value: string | number;
  change?: number;
  icon?: React.ReactNode;
  className?: string;
}

export function Metric({ label, value, change, icon, className }: MetricProps) {
  return (
    <div className={cn("flex items-start gap-3", className)}>
      {icon && (
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-600">
          {icon}
        </div>
      )}
      <div className="min-w-0">
        <p className="text-sm text-navy-500">{label}</p>
        <p className="text-2xl font-bold text-navy-900">{value}</p>
        {change !== undefined && (
          <div className="mt-1 flex items-center gap-1 text-xs">
            {change > 0 ? (
              <TrendingUp className="h-3 w-3 text-green-600" />
            ) : change < 0 ? (
              <TrendingDown className="h-3 w-3 text-red-600" />
            ) : (
              <Minus className="h-3 w-3 text-navy-400" />
            )}
            <span
              className={cn(
                "font-medium",
                change > 0 ? "text-green-600" : change < 0 ? "text-red-600" : "text-navy-400"
              )}
            >
              {change > 0 ? "+" : ""}{change}%
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
