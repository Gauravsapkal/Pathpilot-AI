import { Menu, Sparkles, X } from "lucide-react";
import * as React from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { useScrollLock } from "@/lib/scrollLock";
import { ThemeToggle } from "@/lib/theme";
import { cn } from "@/lib/utils";

const PUBLIC_LINKS = [
  { label: "Careers", to: "/careers" },
  { label: "Jobs", to: "/jobs" },
];

export function PublicNavbar() {
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const location = useLocation();
  const { user } = useAuth();

  useScrollLock(mobileOpen);

  React.useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileOpen]);

  return (
    <header className="glass-nav sticky top-0 z-40 border-b border-border/70">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-primary-foreground"
      >
        Skip to content
      </a>

      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link
          to="/"
          className="flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-purple-600 text-white shadow-sm">
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </span>
          <span className="font-display text-lg font-extrabold tracking-tight text-foreground">
            PathPilot AI
          </span>
        </Link>

        <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">
          {PUBLIC_LINKS.map((link) => {
            const active = location.pathname === link.to;
            return (
              <Link
                key={link.to}
                to={link.to}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "rounded-xl px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  active
                    ? "bg-primary/10 text-primary"
                    : "text-muted-foreground hover:bg-muted/70 hover:text-foreground"
                )}
              >
                {link.label}
              </Link>
            );
          })}
          {user ? (
            <Link
              to={
                user.role === "student" ? "/dashboard" : user.role === "tpo" ? "/tpo" : "/admin"
              }
              className="rounded-lg px-3 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-50 dark:text-cyan-300 dark:hover:bg-indigo-500/15"
            >
              Workspace
            </Link>
          ) : null}
        </nav>

        <div className="hidden items-center gap-2 md:flex">
          <ThemeToggle />
          {user ? (
            <Button asChild variant="accent" size="sm">
              <Link
                to={
                  user.role === "student" ? "/dashboard" : user.role === "tpo" ? "/tpo" : "/admin"
                }
              >
                Open Dashboard
              </Link>
            </Button>
          ) : (
            <>
              <Button asChild variant="ghost" size="sm">
                <Link to="/tpo/login">TPO Portal</Link>
              </Button>
              <Button asChild variant="ghost" size="sm">
                <Link to="/login">Sign In</Link>
              </Button>
              <Button asChild variant="accent" size="sm">
                <Link to="/register">Get Started</Link>
              </Button>
            </>
          )}
        </div>

        <div className="flex items-center gap-1.5 md:hidden">
          <ThemeToggle />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((v) => !v)}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </Button>
        </div>
      </div>

      {mobileOpen && typeof document !== "undefined"
        ? createPortal(
            <div
              className="fixed inset-x-0 bottom-0 top-16 z-50 flex touch-none flex-col overscroll-none md:hidden"
              role="dialog"
              aria-modal="true"
              aria-label="Mobile menu"
            >
              <div
                className="fixed inset-0 top-16 touch-none bg-slate-950/50 backdrop-blur-sm"
                onClick={() => setMobileOpen(false)}
              />
              <div className="sidebar-scroll relative z-10 max-h-full touch-pan-y overflow-y-auto overscroll-contain border-t border-border bg-card px-4 py-4 shadow-elevated">
                <nav aria-label="Mobile main navigation" className="space-y-1">
                  {PUBLIC_LINKS.map((link) => (
                    <Link
                      key={link.to}
                      to={link.to}
                      onClick={() => setMobileOpen(false)}
                      className="block rounded-xl px-3 py-2.5 text-sm font-medium text-foreground hover:bg-muted"
                    >
                      {link.label}
                    </Link>
                  ))}
                </nav>
                <div className="mt-4 flex flex-col gap-2">
                  {user ? (
                    <Button asChild variant="accent" className="w-full">
                      <Link
                        to={
                          user.role === "student"
                            ? "/dashboard"
                            : user.role === "tpo"
                              ? "/tpo"
                              : "/admin"
                        }
                        onClick={() => setMobileOpen(false)}
                      >
                        Open Dashboard
                      </Link>
                    </Button>
                  ) : (
                    <>
                      <Button asChild variant="outline" className="w-full">
                        <Link to="/tpo/login" onClick={() => setMobileOpen(false)}>
                          TPO Placement Portal
                        </Link>
                      </Button>
                      <Button asChild variant="outline" className="w-full">
                        <Link to="/login" onClick={() => setMobileOpen(false)}>
                          Sign In
                        </Link>
                      </Button>
                      <Button asChild variant="accent" className="w-full">
                        <Link to="/register" onClick={() => setMobileOpen(false)}>
                          Create Student Account
                        </Link>
                      </Button>
                    </>
                  )}
                </div>
              </div>
            </div>,
            document.body
          )
        : null}
    </header>
  );
}

export function PublicFooter() {
  return (
    <footer className="glass-nav border-t border-border/70">
      <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-4 px-4 py-8 text-sm text-muted-foreground sm:flex-row sm:items-center sm:px-6 lg:px-8">
        <div>
          <p className="font-display font-bold text-foreground">PathPilot AI</p>
          <p className="text-xs">Your Skills. Your Potential. Your Career.</p>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-xs font-medium">
          <Link to="/careers" className="hover:text-foreground">
            Careers
          </Link>
          <Link to="/jobs" className="hover:text-foreground">
            Jobs
          </Link>
          <Link to="/profile" className="hover:text-foreground">
            Student Profile
          </Link>
        </div>
      </div>
    </footer>
  );
}
