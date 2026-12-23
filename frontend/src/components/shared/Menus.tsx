import {
  Bell,
  Briefcase,
  Building2,
  ChevronDown,
  Compass,
  LayoutDashboard,
  LogOut,
  Settings,
  Shield,
  UserCircle,
} from "lucide-react";
import * as React from "react";
import { Link, useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DEMO_NOTIFICATIONS } from "@/data/demoData";
import { useAuth } from "@/lib/auth";
import { useRealtime } from "@/lib/realtime";
import { cn } from "@/lib/utils";

export function NotificationMenu() {
  const { user } = useAuth();
  const { connected, notifications: liveNotifications, markAllRead: markLiveRead } = useRealtime();
  const [open, setOpen] = React.useState(false);
  const [demoItems, setDemoItems] = React.useState(DEMO_NOTIFICATIONS);
  const containerRef = React.useRef<HTMLDivElement>(null);
  const isAuthenticated = Boolean(user?.is_verified);
  const items = isAuthenticated ? liveNotifications : demoItems;

  React.useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onDocClick);
    window.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("pointerdown", onDocClick);
      window.removeEventListener("keydown", onEsc);
    };
  }, [open]);

  const unreadCount = items.filter((n) => n.unread).length;

  return (
    <div className="relative" ref={containerRef}>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label="Open notifications"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((v) => !v)}
        className="relative"
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unreadCount > 0 ? (
          <span className="absolute right-1.5 top-1.5 flex h-2 w-2 rounded-full bg-indigo-600" />
        ) : null}
      </Button>

      {open ? (
        <div
          role="menu"
          className="fixed inset-x-3 top-[4.25rem] z-[80] max-h-[75dvh] overflow-y-auto overscroll-contain rounded-2xl border border-border bg-popover p-2 shadow-elevated sm:absolute sm:inset-x-auto sm:right-0 sm:top-auto sm:mt-2 sm:w-80"
        >
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold">Notifications</span>
              {isAuthenticated ? (
                <Badge variant={connected ? "success" : "secondary"}>
                  {connected ? "Live" : "Offline"}
                </Badge>
              ) : (
                <Badge variant="demo">Preview</Badge>
              )}
            </div>
            <button
              type="button"
              onClick={() => {
                if (isAuthenticated) {
                  markLiveRead();
                } else {
                  setDemoItems((prev) => prev.map((item) => ({ ...item, unread: false })));
                }
              }}
              className="text-xs font-medium text-indigo-600 hover:text-indigo-700"
            >
              Mark all read
            </button>
          </div>

          <div className="mt-1 space-y-1">
            {items.length === 0 ? (
              <p className="px-3 py-4 text-center text-xs text-muted-foreground">
                No new live updates yet. Job syncs and application updates appear here automatically.
              </p>
            ) : (
              items.map((item) => (
                <Link
                  key={item.id}
                  to={item.href}
                  role="menuitem"
                  onClick={() => setOpen(false)}
                  className={cn(
                    "block rounded-xl px-3 py-2.5 text-sm transition-colors hover:bg-muted/70",
                    item.unread ? "bg-indigo-50/50 dark:bg-indigo-500/15" : ""
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-medium text-foreground">{item.title}</p>
                    <span className="shrink-0 text-[11px] text-muted-foreground">
                      {item.timeAgo}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-muted-foreground">{item.description}</p>
                </Link>
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function ProfileMenu({ mode = "student" }: { mode?: "student" | "tpo" | "admin" }) {
  const [open, setOpen] = React.useState(false);
  const containerRef = React.useRef<HTMLDivElement>(null);
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  React.useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onDocClick);
    window.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("pointerdown", onDocClick);
      window.removeEventListener("keydown", onEsc);
    };
  }, [open]);

  const handleSignOut = async () => {
    setOpen(false);
    await logout();
    navigate("/login");
  };

  const displayEmail = user?.email ?? "Guest Preview";
  const initials = displayEmail.slice(0, 2).toUpperCase();
  const roleLabel = user ? user.role.replace("_", " ") : mode;
  const isAdmin = user?.role === "admin" || user?.role === "super_admin";
  const isTpo = user?.role === "tpo";

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        aria-label="Open profile menu"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-2 rounded-xl border border-border bg-card px-2.5 py-1.5 text-left text-sm shadow-sm transition hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-600 to-purple-600 text-xs font-bold text-white">
          {initials}
        </span>
        <span className="hidden sm:block">
          <span className="block max-w-[140px] truncate text-xs font-semibold leading-tight text-foreground">
            {displayEmail}
          </span>
          <span className="block text-[11px] capitalize text-muted-foreground">{roleLabel}</span>
        </span>
        <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
      </button>

      {open ? (
        <div
          role="menu"
          className="fixed right-3 top-[4.25rem] z-[80] max-h-[75dvh] w-60 max-w-[calc(100vw-1.5rem)] overflow-y-auto overscroll-contain rounded-2xl border border-border bg-popover p-1.5 shadow-elevated sm:absolute sm:right-0 sm:top-auto sm:mt-2"
        >
          <div className="border-b border-border px-3 py-2">
            <p className="truncate text-xs font-semibold text-foreground">{displayEmail}</p>
            <p className="text-[11px] capitalize text-muted-foreground">
              {user ? `${roleLabel} · ${user.is_verified ? "Verified" : "Unverified"}` : "Guest"}
            </p>
          </div>
          <div className="py-1">
            {user ? (
              <>
                {isTpo ? (
                  <>
                    <Link
                      to="/tpo"
                      role="menuitem"
                      onClick={() => setOpen(false)}
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                    >
                      <LayoutDashboard className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                      TPO Placement Portal
                    </Link>
                    <Link
                      to="/tpo?tab=opportunities"
                      role="menuitem"
                      onClick={() => setOpen(false)}
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                    >
                      <Briefcase className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                      Manage Campus Drives
                    </Link>
                    <Link
                      to="/tpo?tab=profile"
                      role="menuitem"
                      onClick={() => setOpen(false)}
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                    >
                      <Building2 className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                      Institution Profile
                    </Link>
                  </>
                ) : (
                  <>
                    <Link
                      to="/dashboard"
                      role="menuitem"
                      onClick={() => setOpen(false)}
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                    >
                      <LayoutDashboard
                        className="h-4 w-4 text-muted-foreground"
                        aria-hidden="true"
                      />
                      Student Dashboard
                    </Link>
                    <Link
                      to="/profile"
                      role="menuitem"
                      onClick={() => setOpen(false)}
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                    >
                      <UserCircle className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                      My Profile
                    </Link>
                  </>
                )}
                {isAdmin ? (
                  <Link
                    to="/admin"
                    role="menuitem"
                    onClick={() => setOpen(false)}
                    className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                  >
                    <Shield className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                    Admin Portal
                  </Link>
                ) : null}
                <Link
                  to="/settings"
                  role="menuitem"
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-muted/70"
                >
                  <Settings className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                  Account Settings
                </Link>
              </>
            ) : null}
          </div>
          <div className="border-t border-border pt-1">
            {user ? (
              <button
                type="button"
                role="menuitem"
                onClick={() => void handleSignOut()}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-700 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/15"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Sign Out
              </button>
            ) : (
              <Link
                to="/login"
                role="menuitem"
                onClick={() => setOpen(false)}
                className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-indigo-700 hover:bg-indigo-50 dark:text-cyan-300 dark:hover:bg-indigo-500/15"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Sign In
              </Link>
            )}
            <Link
              to="/"
              role="menuitem"
              onClick={() => setOpen(false)}
              className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted-foreground hover:bg-muted/70"
            >
              <Compass className="h-4 w-4" aria-hidden="true" />
              Public Landing Page
            </Link>
          </div>
        </div>
      ) : null}
    </div>
  );
}
