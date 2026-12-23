import {
  Bot,
  Briefcase,
  Building2,
  ClipboardCheck,
  Compass,
  FileText,
  FolderGit2,
  GitCompare,
  Layers,
  LayoutDashboard,
  type LucideIcon,
  MessageCircleQuestion,
  PanelLeftClose,
  Settings,
  Shield,
  Sparkles,
  UserCircle,
  X,
} from "lucide-react";
import * as React from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { useScrollLock } from "@/lib/scrollLock";
import { cn } from "@/lib/utils";

interface SidebarProps {
  mode: "student" | "tpo" | "admin";
  mobileOpen: boolean;
  desktopHidden?: boolean;
  onToggleDesktop?: () => void;
  onCloseMobile: () => void;
}

interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
}

interface NavGroup {
  title: string;
  items: NavItem[];
}

const STUDENT_NAV_GROUPS: NavGroup[] = [
  {
    title: "Overview",
    items: [
      { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
      { label: "My Profile", to: "/profile", icon: UserCircle },
    ],
  },
  {
    title: "Career & Learning",
    items: [
      { label: "Career Assessment", to: "/assessment", icon: ClipboardCheck },
      { label: "Explore Careers", to: "/careers", icon: Compass },
      { label: "Skill Gaps", to: "/skill-gaps", icon: GitCompare },
      { label: "Learning Roadmap", to: "/roadmap", icon: Layers },
    ],
  },
  {
    title: "Placements & AI",
    items: [
      { label: "Job Discovery", to: "/jobs", icon: Briefcase },
      { label: "AI Assistant", to: "/assistant", icon: Bot },
      { label: "Resume Analyser", to: "/resume", icon: FileText },
      { label: "Projects & Portfolio", to: "/projects", icon: FolderGit2 },
      { label: "Interview Prep", to: "/interview-prep", icon: MessageCircleQuestion },
    ],
  },
  {
    title: "Account",
    items: [{ label: "Settings", to: "/settings", icon: Settings }],
  },
];

const TPO_NAV_GROUPS: NavGroup[] = [
  {
    title: "Placement Cell",
    items: [
      { label: "TPO Overview", to: "/tpo", icon: LayoutDashboard },
      { label: "Manage Drives", to: "/tpo?tab=opportunities", icon: FileText },
      { label: "Institution Profile", to: "/tpo?tab=profile", icon: Building2 },
      { label: "Live Job Board", to: "/jobs", icon: Briefcase },
    ],
  },
  {
    title: "Account",
    items: [{ label: "Account & Settings", to: "/settings", icon: Settings }],
  },
];

const ADMIN_NAV_GROUPS: NavGroup[] = [
  {
    title: "Administration",
    items: [
      { label: "Admin Overview", to: "/admin", icon: Shield },
      { label: "Careers Catalog", to: "/careers", icon: Compass },
      { label: "Job Providers", to: "/jobs", icon: Briefcase },
      { label: "Student Dashboard", to: "/dashboard", icon: LayoutDashboard },
    ],
  },
  {
    title: "Account",
    items: [{ label: "Settings", to: "/settings", icon: Settings }],
  },
];

export function Sidebar({
  mode,
  mobileOpen,
  desktopHidden = false,
  onToggleDesktop,
  onCloseMobile,
}: SidebarProps) {
  const location = useLocation();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin" || user?.role === "super_admin";
  const isTpo = user?.role === "tpo";
  const navGroups =
    mode === "admin" ? ADMIN_NAV_GROUPS : mode === "tpo" ? TPO_NAV_GROUPS : STUDENT_NAV_GROUPS;

  const renderContent = (isMobileDrawer: boolean) => (
    <div className="flex h-full min-h-0 flex-col bg-transparent">
      {/* Sticky brand header aligned seamlessly to top bar height (h-16) */}
      <div className="flex h-16 shrink-0 items-center justify-between border-b border-border/70 px-4">
        <Link
          to="/"
          onClick={onCloseMobile}
          className="flex min-w-0 items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span
            className={cn(
              "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-white shadow-sm ring-1 ring-white/20",
              mode === "tpo"
                ? "bg-gradient-to-br from-slate-900 via-blue-700 to-cyan-500"
                : mode === "admin"
                  ? "bg-gradient-to-br from-slate-900 via-indigo-700 to-violet-600"
                  : "bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500"
            )}
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </span>
          <span className="min-w-0 truncate">
            <span className="block truncate font-display text-base font-bold tracking-tight text-foreground">
              PathPilot AI
            </span>
            <span className="block truncate text-[11px] font-medium text-muted-foreground">
              {mode === "admin"
                ? "Admin Console"
                : mode === "tpo"
                  ? "TPO Placement Portal"
                  : "Student Workspace"}
            </span>
          </span>
        </Link>

        {isMobileDrawer ? (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="h-8 w-8 rounded-lg lg:hidden"
            aria-label="Close navigation sidebar"
            onClick={onCloseMobile}
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </Button>
        ) : onToggleDesktop ? (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="hidden h-8 w-8 shrink-0 rounded-lg text-muted-foreground hover:text-foreground lg:inline-flex"
            aria-label="Collapse navigation sidebar"
            title="Hide sidebar (Ctrl+B)"
            onClick={onToggleDesktop}
          >
            <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
          </Button>
        ) : null}
      </div>

      {/* Scrollable grouped navigation list */}
      <nav
        aria-label="Workspace navigation"
        className="sidebar-scroll flex-1 touch-pan-y space-y-4 overflow-y-auto overscroll-contain px-3 py-4"
      >
        {navGroups.map((group) => (
          <div key={group.title} className="space-y-1">
            <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground/75">
              {group.title}
            </p>
            {group.items.map((item) => {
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
                  onClick={onCloseMobile}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "group relative flex items-center gap-3 rounded-xl px-3 py-2 text-[13.5px] font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active
                      ? mode === "tpo"
                        ? "bg-gradient-to-r from-cyan-500/15 via-blue-600/10 to-transparent text-cyan-800 shadow-sm ring-1 ring-cyan-500/25 before:absolute before:bottom-2 before:left-0 before:top-2 before:w-[3px] before:rounded-full before:bg-cyan-500 dark:text-cyan-200"
                        : mode === "admin"
                          ? "bg-gradient-to-r from-violet-600/15 via-indigo-500/10 to-transparent text-indigo-700 shadow-sm ring-1 ring-violet-500/25 before:absolute before:bottom-2 before:left-0 before:top-2 before:w-[3px] before:rounded-full before:bg-violet-500 dark:text-violet-200"
                          : "bg-gradient-to-r from-blue-600/15 via-indigo-500/10 to-transparent text-blue-700 shadow-sm ring-1 ring-blue-500/20 before:absolute before:bottom-2 before:left-0 before:top-2 before:w-[3px] before:rounded-full before:bg-blue-500 dark:text-cyan-200"
                      : "text-muted-foreground hover:bg-muted/65 hover:text-foreground"
                  )}
                >
                  <Icon
                    className={cn(
                      "h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-105",
                      active ? "text-current" : "text-muted-foreground/85 group-hover:text-foreground"
                    )}
                    aria-hidden="true"
                  />
                  <span className="truncate">{item.label}</span>
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      {/* Pinned session footer */}
      <div className="shrink-0 border-t border-border/60 p-3">
        <div className="space-y-2.5 rounded-2xl border border-border/70 bg-muted/45 p-3 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2">
              <span
                className={cn(
                  "h-2 w-2 shrink-0 rounded-full",
                  user?.is_verified
                    ? "bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.6)]"
                    : "bg-amber-500"
                )}
                aria-hidden="true"
              />
              <span className="truncate text-xs font-semibold text-foreground">
                {user ? "Active Session" : "Guest Preview"}
              </span>
            </div>
            <Badge variant={user?.is_verified ? "success" : "secondary"}>
              {user ? (user.is_verified ? "Verified" : "Unverified") : "Public"}
            </Badge>
          </div>
          {isAdmin ? (
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to={mode === "admin" ? "/dashboard" : "/admin"} onClick={onCloseMobile}>
                {mode === "admin" ? "Switch to Student View" : "Open Admin Portal"}
              </Link>
            </Button>
          ) : isTpo ? (
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to="/tpo?tab=profile" onClick={onCloseMobile}>
                Edit TPO Profile
              </Link>
            </Button>
          ) : (
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to={user ? "/profile" : "/login"} onClick={onCloseMobile}>
                {user ? "Edit Student Profile" : "Sign In to Save Progress"}
              </Link>
            </Button>
          )}
        </div>
      </div>
    </div>
  );

  useScrollLock(mobileOpen);

  React.useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onCloseMobile();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileOpen, onCloseMobile]);

  return (
    <>
      <aside
        data-testid="desktop-sidebar"
        aria-label="Primary sidebar"
        aria-hidden={desktopHidden}
        className={cn(
          "glass-nav hidden shrink-0 overflow-hidden transition-[width,opacity] duration-200 ease-out lg:sticky lg:top-0 lg:block lg:h-screen",
          desktopHidden
            ? "pointer-events-none lg:w-0 lg:border-r-0 lg:opacity-0"
            : "lg:w-[264px] lg:border-r lg:border-border/70 lg:opacity-100"
        )}
      >
        <div className="h-full w-[264px]">{renderContent(false)}</div>
      </aside>

      {mobileOpen && typeof document !== "undefined"
        ? createPortal(
            <div
              className="fixed inset-0 z-[90] flex touch-none overscroll-none lg:hidden"
              role="dialog"
              aria-modal="true"
              aria-label="Mobile navigation"
            >
              <div
                className="fixed inset-0 touch-none bg-slate-950/55 backdrop-blur-sm"
                onClick={onCloseMobile}
              />
              <aside className="glass-nav relative z-10 h-full w-72 max-w-[85vw] overscroll-contain border-r border-border/70 shadow-elevated">
                {renderContent(true)}
              </aside>
            </div>,
            document.body
          )
        : null}
    </>
  );
}
