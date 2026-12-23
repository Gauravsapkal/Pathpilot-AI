import { Briefcase, Building2, Compass, FileText, LayoutDashboard, MessageSquare, Settings, Shield, UserCircle } from "lucide-react";
import * as React from "react";
import { Link, useLocation } from "react-router-dom";

import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

interface NavTabItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
}

const STUDENT_TABS: NavTabItem[] = [
  { label: "Home", to: "/dashboard", icon: LayoutDashboard },
  { label: "Jobs", to: "/jobs", icon: Briefcase },
  { label: "AI Chat", to: "/assistant", icon: MessageSquare },
  { label: "Resume", to: "/resume", icon: FileText },
  { label: "Profile", to: "/profile", icon: UserCircle },
];

const TPO_TABS: NavTabItem[] = [
  { label: "Portal", to: "/tpo", icon: LayoutDashboard },
  { label: "Drives", to: "/tpo?tab=opportunities", icon: Briefcase },
  { label: "Profile", to: "/tpo?tab=profile", icon: Building2 },
  { label: "Settings", to: "/settings", icon: Settings },
];

const ADMIN_TABS: NavTabItem[] = [
  { label: "Console", to: "/admin", icon: Shield },
  { label: "Jobs", to: "/jobs", icon: Briefcase },
  { label: "Careers", to: "/careers", icon: Compass },
  { label: "Settings", to: "/settings", icon: Settings },
];

function useKeyboardVisible(): boolean {
  const [keyboardOpen, setKeyboardOpen] = React.useState(false);

  React.useEffect(() => {
    const initialHeight = window.innerHeight;
    let focusOpen = false;

    const recompute = () => {
      const vv = window.visualViewport;
      const viewportShrunk = vv ? vv.height < initialHeight * 0.78 : false;
      setKeyboardOpen(focusOpen || viewportShrunk);
    };

    const onFocusIn = (ev: FocusEvent) => {
      const target = ev.target as HTMLElement | null;
      if (!target) return;
      if (
        target.tagName === "INPUT" ||
        target.tagName === "TEXTAREA" ||
        target.tagName === "SELECT" ||
        target.isContentEditable
      ) {
        const inputType = (target as HTMLInputElement).type;
        if (inputType !== "checkbox" && inputType !== "radio" && inputType !== "button") {
          focusOpen = true;
          recompute();
        }
      }
    };

    const onFocusOut = () => {
      focusOpen = false;
      window.setTimeout(recompute, 120);
    };

    window.visualViewport?.addEventListener("resize", recompute);
    document.addEventListener("focusin", onFocusIn);
    document.addEventListener("focusout", onFocusOut);
    return () => {
      window.visualViewport?.removeEventListener("resize", recompute);
      document.removeEventListener("focusin", onFocusIn);
      document.removeEventListener("focusout", onFocusOut);
    };
  }, []);

  return keyboardOpen;
}

export function MobileBottomNav({ mode = "student" }: { mode?: "student" | "tpo" | "admin" }) {
  const location = useLocation();
  const { user } = useAuth();
  const keyboardOpen = useKeyboardVisible();

  if (!user || keyboardOpen) return null;

  const tabs = mode === "admin" ? ADMIN_TABS : mode === "tpo" ? TPO_TABS : STUDENT_TABS;

  return (
    <nav
      aria-label="Mobile bottom navigation"
      className="glass-nav fixed inset-x-0 bottom-0 z-40 border-t border-border/75 pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_24px_rgba(2,6,23,0.14)] lg:hidden"
    >
      <div
        className="mx-auto grid max-w-lg items-center px-1"
        style={{ gridTemplateColumns: `repeat(${tabs.length}, minmax(0, 1fr))` }}
      >
        {tabs.map((item) => {
          const Icon = item.icon;
          const [itemPath, itemSearch] = item.to.split("?");
          const activeTab = new URLSearchParams(location.search).get("tab");
          const itemTab = itemSearch ? new URLSearchParams(itemSearch).get("tab") : null;
          const active =
            location.pathname === itemPath &&
            (itemTab
              ? activeTab === itemTab
              : itemPath !== "/tpo" || !activeTab || activeTab === "all" || activeTab === "overview");
          return (
            <Link
              key={item.to}
              to={item.to}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex min-h-[54px] flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[10.5px] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                active ? "text-primary dark:text-cyan-300" : "text-muted-foreground hover:text-foreground"
              )}
            >
              <span
                className={cn(
                  "flex h-7 w-12 items-center justify-center rounded-full transition-colors",
                  active ? "bg-primary/15 dark:bg-cyan-400/20" : "bg-transparent"
                )}
              >
                <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
              </span>
              <span className="max-w-full truncate">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
