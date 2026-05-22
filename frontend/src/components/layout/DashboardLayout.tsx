"use client";

import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { useDashboardSocket } from "@/hooks/useDashboardSocket";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";

export function DashboardLayout({ children }: { children: React.ReactNode }) {
  useDashboardSocket();

  return (
    <div className="flex h-screen bg-navy-50">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar />
        <main className="flex-1 overflow-y-auto p-6">
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
