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
  MessageCircleQuestion,
  Settings,
  Shield,
  Sparkles,
  UserCircle,
  X,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

interface SidebarProps {
  mode: "student" | "tpo" | "admin";
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const STUDENT_NAV = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "My Profile", to: "/profile", icon: UserCircle },
  { label: "Career Assessment", to: "/assessment", icon: ClipboardCheck },
  { label: "Explore Careers", to: "/careers", icon: Compass },
  { label: "Skill Gaps", to: "/skill-gaps", icon: GitCompare },
  { label: "Learning Roadmap", to: "/roadmap", icon: Layers },
  { label: "Job Discovery", to: "/jobs", icon: Briefcase },
  { label: "AI Assistant", to: "/assistant", icon: Bot },
  { label: "Resume Analyser", to: "/resume", icon: FileText },
  { label: "Projects & Portfolio", to: "/projects", icon: FolderGit2 },
  { label: "Interview Prep", to: "/interview-prep", icon: MessageCircleQuestion },
  { label: "Settings", to: "/settings", icon: Settings },
];

const TPO_NAV = [
  { label: "TPO Overview", to: "/tpo", icon: Building2 },
  { label: "Jobs Board", to: "/jobs", icon: Briefcase },
  { label: "Settings", to: "/settings", icon: Settings },
];

const ADMIN_NAV = [
  { label: "Admin Overview", to: "/admin", icon: Shield },
  { label: "Careers Catalog", to: "/careers", icon: Compass },
  { label: "Job Providers", to: "/jobs", icon: Briefcase },
  { label: "Student Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Settings", to: "/settings", icon: Settings },
];

export function Sidebar({ mode, mobileOpen, onCloseMobile }: SidebarProps) {
  const location = useLocation();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin" || user?.role === "super_admin";
  const isTpo = user?.role === "tpo";
  const navItems = mode === "admin" ? ADMIN_NAV : mode === "tpo" ? TPO_NAV : STUDENT_NAV;

  const content = (
    <div className="flex h-full flex-col justify-between bg-card px-3 py-5">
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2">
          <Link
            to="/"
            onClick={onCloseMobile}
            className="flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <span
              className={cn(
                "flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-sm",
                mode === "tpo"
                  ? "bg-gradient-to-br from-slate-900 via-blue-700 to-cyan-500"
                  : mode === "admin"
                    ? "bg-gradient-to-br from-slate-900 via-indigo-700 to-violet-600"
                    : "bg-gradient-to-br from-blue-600 via-indigo-600 to-cyan-500"
              )}
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </span>
            <span>
              <span className="block font-display text-base font-bold tracking-tight text-foreground">
                PathPilot AI
              </span>
              <span className="block text-[11px] font-medium text-muted-foreground">
                {mode === "admin"
                  ? "Admin Console"
                  : mode === "tpo"
                    ? "TPO Placement Portal"
                    : "Student Workspace"}
              </span>
            </span>
          </Link>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-label="Close navigation sidebar"
            onClick={onCloseMobile}
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>

        <nav aria-label="Workspace navigation" className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                onClick={onCloseMobile}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  active
                    ? mode === "tpo"
                      ? "bg-gradient-to-r from-cyan-500/15 to-blue-600/10 text-cyan-800 shadow-sm ring-1 ring-cyan-500/25 dark:text-cyan-200"
                      : "bg-gradient-to-r from-blue-600/15 to-indigo-500/10 text-blue-700 shadow-sm ring-1 ring-blue-500/20 dark:text-cyan-200"
                    : "text-muted-foreground hover:bg-muted/70 hover:text-foreground"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="space-y-3 rounded-2xl border border-border bg-muted/40 p-3.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-foreground">
            {user ? "Authenticated Session" : "Guest Preview"}
          </span>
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
            <Link to="/tpo" onClick={onCloseMobile}>
              TPO Placement Overview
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
  );

  return (
    <>
      <aside className="glass-nav hidden w-64 shrink-0 border-r border-border/70 lg:block">
        {content}
      </aside>

      {mobileOpen ? (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-sm" onClick={onCloseMobile} />
          <aside className="glass-nav relative z-10 h-full w-72 max-w-[85vw] border-r border-border/70 shadow-elevated">
            {content}
          </aside>
        </div>
      ) : null}
    </>
  );
}
