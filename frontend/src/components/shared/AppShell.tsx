import * as React from "react";

import { Header } from "@/components/shared/Header";
import { MobileBottomNav } from "@/components/shared/MobileBottomNav";
import { Sidebar } from "@/components/shared/Sidebar";
import { useAuth } from "@/lib/auth";
import { resolveWorkspaceMode, type WorkspaceMode } from "@/lib/workspace";

const SIDEBAR_STORAGE_KEY = "pathpilot.sidebar.hidden";

interface AppShellProps {
  title: string;
  mode?: WorkspaceMode;
  children: React.ReactNode;
}

export function AppShell({ title, mode, children }: AppShellProps) {
  const { user } = useAuth();
  const effectiveMode = mode ?? resolveWorkspaceMode(user?.role);
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [desktopHidden, setDesktopHidden] = React.useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true";
    } catch {
      return false;
    }
  });

  const toggleDesktopSidebar = React.useCallback(() => {
    setDesktopHidden((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      } catch {
        // Ignore storage errors in restricted browsing contexts
      }
      return next;
    });
  }, []);

  React.useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "b") {
        const target = event.target as HTMLElement | null;
        if (
          target &&
          (target.tagName === "INPUT" ||
            target.tagName === "TEXTAREA" ||
            target.tagName === "SELECT" ||
            target.isContentEditable)
        ) {
          return;
        }
        event.preventDefault();
        toggleDesktopSidebar();
      } else if (event.key === "Escape" && mobileOpen) {
        setMobileOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen, toggleDesktopSidebar]);

  return (
    <div className="app-mesh-bg flex min-h-screen bg-background text-foreground transition-colors duration-200">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-primary-foreground"
      >
        Skip to content
      </a>

      <Sidebar
        mode={effectiveMode}
        mobileOpen={mobileOpen}
        desktopHidden={desktopHidden}
        onToggleDesktop={toggleDesktopSidebar}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          title={title}
          mode={effectiveMode}
          sidebarHidden={desktopHidden}
          onToggleSidebar={toggleDesktopSidebar}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />
        <main
          id="main-content"
          className={
            user
              ? "animate-fade-in-up mx-auto w-full max-w-7xl flex-1 space-y-4 px-3 py-4 pb-24 min-[360px]:px-4 sm:space-y-6 sm:p-6 sm:pb-24 lg:p-8 lg:pb-8"
              : "animate-fade-in-up mx-auto w-full max-w-7xl flex-1 space-y-4 px-3 py-4 min-[360px]:px-4 sm:space-y-6 sm:p-6 lg:p-8"
          }
        >
          {children}
        </main>
        <MobileBottomNav mode={effectiveMode} />
      </div>
    </div>
  );
}
