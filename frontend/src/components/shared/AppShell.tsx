import * as React from "react";

import { Header } from "@/components/shared/Header";
import { Sidebar } from "@/components/shared/Sidebar";

interface AppShellProps {
  title: string;
  mode?: "student" | "tpo" | "admin";
  children: React.ReactNode;
}

export function AppShell({ title, mode = "student", children }: AppShellProps) {
  const [mobileOpen, setMobileOpen] = React.useState(false);

  return (
    <div className="app-mesh-bg flex min-h-screen bg-background text-foreground transition-colors duration-200">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-primary-foreground"
      >
        Skip to content
      </a>

      <Sidebar mode={mode} mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header title={title} mode={mode} onOpenMobileMenu={() => setMobileOpen(true)} />
        <main
          id="main-content"
          className="animate-fade-in-up mx-auto w-full max-w-7xl flex-1 space-y-6 p-4 sm:p-6 lg:p-8"
        >
          {children}
        </main>
      </div>
    </div>
  );
}
