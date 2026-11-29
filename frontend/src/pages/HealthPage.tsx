import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Database,
  RefreshCw,
  Server,
  ShieldCheck,
} from "lucide-react";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { API_BASE_URL, fetchHealth, fetchReadiness } from "@/lib/api";
import { cn } from "@/lib/utils";

export function HealthPage() {
  const healthQuery = useQuery({
    queryKey: ["system-health"],
    queryFn: fetchHealth,
    retry: 1,
  });

  const readinessQuery = useQuery({
    queryKey: ["system-readiness"],
    queryFn: fetchReadiness,
    retry: 1,
  });

  const handleRefresh = () => {
    void healthQuery.refetch();
    void readinessQuery.refetch();
  };

  const isRefreshing = healthQuery.isFetching || readinessQuery.isFetching;
  const readiness = readinessQuery.data?.payload.data;

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="flex-1 bg-gradient-to-b from-indigo-50/70 via-background to-background px-4 py-10 sm:px-6 lg:px-8"
      >
        <div className="mx-auto max-w-4xl space-y-6">
          <header className="flex flex-col gap-4 rounded-2xl border border-border bg-card p-6 shadow-soft sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="inline-flex items-center gap-2 rounded-full bg-secondary px-3 py-1 text-xs font-semibold text-secondary-foreground">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Live Backend &amp; Infrastructure Diagnostics
              </div>
              <h1 className="font-display text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
                PathPilot AI — System Health
              </h1>
              <p className="text-sm text-muted-foreground">
                Your Skills. Your Potential. Your Career. · API target:{" "}
                <code className="rounded bg-muted px-1.5 py-0.5 text-xs">{API_BASE_URL}</code>
              </p>
            </div>

            <Button type="button" onClick={handleRefresh} disabled={isRefreshing}>
              <RefreshCw
                className={cn("h-4 w-4", isRefreshing && "animate-spin")}
                aria-hidden="true"
              />
              {isRefreshing ? "Checking..." : "Re-check Services"}
            </Button>
          </header>

          <section className="grid gap-4 sm:grid-cols-2" aria-label="Service status cards">
            <div className="rounded-2xl border border-border bg-card p-6 shadow-soft">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <Server className="h-5 w-5 text-primary" aria-hidden="true" />
                  <h2 className="text-base font-semibold">FastAPI Backend</h2>
                </div>
                {healthQuery.isPending ? (
                  <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium text-muted-foreground">
                    Checking...
                  </span>
                ) : healthQuery.isError ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-1 text-xs font-semibold text-red-700">
                    <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Unreachable
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Healthy (HTTP 200)
                  </span>
                )}
              </div>

              {healthQuery.data ? (
                <dl className="mt-4 space-y-2 text-sm">
                  <div className="flex justify-between gap-2 border-b border-border/60 pb-1.5">
                    <dt className="text-muted-foreground">Service</dt>
                    <dd className="font-medium">{healthQuery.data.data.service}</dd>
                  </div>
                  <div className="flex justify-between gap-2 border-b border-border/60 pb-1.5">
                    <dt className="text-muted-foreground">Version</dt>
                    <dd className="font-mono text-xs">{healthQuery.data.data.version}</dd>
                  </div>
                  <div className="flex justify-between gap-2 border-b border-border/60 pb-1.5">
                    <dt className="text-muted-foreground">Environment</dt>
                    <dd className="font-medium capitalize">{healthQuery.data.data.environment}</dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-muted-foreground">Request ID</dt>
                    <dd className="font-mono text-xs">{healthQuery.data.meta.request_id}</dd>
                  </div>
                </dl>
              ) : healthQuery.isError ? (
                <p className="mt-4 text-sm text-red-700">
                  {(healthQuery.error as Error).message}. Ensure the FastAPI server is running on
                  port 8000.
                </p>
              ) : (
                <p className="mt-4 text-sm text-muted-foreground">Contacting backend API...</p>
              )}
            </div>

            <div className="rounded-2xl border border-border bg-card p-6 shadow-soft">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <Database className="h-5 w-5 text-accent" aria-hidden="true" />
                  <h2 className="text-base font-semibold">Core Dependencies</h2>
                </div>
                {readinessQuery.isPending ? (
                  <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium text-muted-foreground">
                    Checking...
                  </span>
                ) : readiness?.status === "ok" ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
                    <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                    All Ready
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800">
                    <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Degraded
                  </span>
                )}
              </div>

              {readiness ? (
                <ul className="mt-4 space-y-3">
                  {Object.entries(readiness.dependencies).map(([name, info]) => (
                    <li
                      key={name}
                      className="flex items-start justify-between gap-3 rounded-xl border border-border/70 bg-muted/30 px-3.5 py-2.5 text-sm"
                    >
                      <div>
                        <p className="font-medium capitalize">{name}</p>
                        {info.detail ? (
                          <p className="mt-0.5 text-xs text-muted-foreground">{info.detail}</p>
                        ) : null}
                      </div>
                      <span
                        className={cn(
                          "rounded-full px-2.5 py-0.5 text-xs font-semibold",
                          info.status === "ok"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-red-50 text-red-700"
                        )}
                      >
                        {info.status === "ok" ? "Connected" : "Unavailable"}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : readinessQuery.isError ? (
                <p className="mt-4 text-sm text-red-700">
                  Could not retrieve dependency readiness from backend.
                </p>
              ) : (
                <p className="mt-4 text-sm text-muted-foreground">
                  Inspecting PostgreSQL and Redis...
                </p>
              )}
            </div>
          </section>
        </div>
      </main>

      <PublicFooter />
    </div>
  );
}
