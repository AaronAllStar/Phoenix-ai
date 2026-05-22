import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Phoenix AaaS — Enterprise Agent Platform",
  description: "Multi-agent AI platform for enterprise decision-making",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-navy-50">{children}</body>
    </html>
  );
}
