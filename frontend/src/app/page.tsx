"use client";

import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { useAppStore } from "@/stores/app";
import { ExecutiveCockpit } from "@/components/pages/ExecutiveCockpit";
import { LogisticsCommandCenter } from "@/components/pages/LogisticsCommandCenter";
import { DataInsightStudio } from "@/components/pages/DataInsightStudio";
import { RiskComplianceMonitor } from "@/components/pages/RiskComplianceMonitor";
import { StrategySimulator } from "@/components/pages/StrategySimulator";
import { AgentBuilder } from "@/components/pages/AgentBuilder";
import type { ActiveSection } from "@/types";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/Skeleton";

const PAGES: Record<ActiveSection, React.ComponentType> = {
  cockpit: ExecutiveCockpit,
  logistics: LogisticsCommandCenter,
  data: DataInsightStudio,
  risk: RiskComplianceMonitor,
  strategy: StrategySimulator,
  builder: AgentBuilder,
};

function PageSkeleton() {
  return (
    <div className="space-y-6">
      <Skeleton className="h-8 w-64" />
      <div className="grid grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="rounded-xl border border-navy-100 bg-white p-5">
            <Skeleton className="mb-3 h-4 w-20" />
            <Skeleton className="h-8 w-16" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2">
          <Skeleton className="h-96 rounded-xl" />
        </div>
        <Skeleton className="h-96 rounded-xl" />
      </div>
    </div>
  );
}

export default function Home() {
  const activeSection = useAppStore((s) => s.activeSection);
  const Page = PAGES[activeSection] || ExecutiveCockpit;

  return (
    <DashboardLayout>
      <Suspense fallback={<PageSkeleton />}>
        <Page />
      </Suspense>
    </DashboardLayout>
  );
}
