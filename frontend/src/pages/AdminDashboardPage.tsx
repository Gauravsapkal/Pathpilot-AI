import { Activity, Database, Layers, Shield, Users } from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { CareerDemandBarChart } from "@/components/shared/Charts";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { EmptyState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { DEMO_ADMIN_CAREER_DEMAND, DEMO_ADMIN_PROVIDERS } from "@/data/demoData";

export function AdminDashboardPage() {
  const [activeTab, setActiveTab] = React.useState("overview");

  return (
    <AppShell title="Admin Operations Portal" mode="admin">
      <DemoBanner
        title="Admin UI Layout Preview"
        description="Server-side RBAC, live analytics queries, and audit logging activate in Phases 3 and 10."
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs
          value={activeTab}
          onValueChange={setActiveTab}
          items={[
            { id: "overview", label: "Platform Overview" },
            { id: "providers", label: "Job Providers", count: DEMO_ADMIN_PROVIDERS.length },
            { id: "audit", label: "Audit Log Shell" },
          ]}
        />
        <Button asChild variant="outline" size="sm">
          <Link to="/health">Inspect Live Backend Health</Link>
        </Button>
      </div>

      {activeTab === "overview" ? (
        <>
          <section aria-label="Admin summary KPIs" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  <span>Registered Students</span>
                  <Users className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                </CardDescription>
                <CardTitle className="font-display text-2xl font-extrabold">1,420</CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant="demo">Demo Metric</Badge>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  <span>Catalog Careers</span>
                  <Layers className="h-4 w-4 text-purple-600" aria-hidden="true" />
                </CardDescription>
                <CardTitle className="font-display text-2xl font-extrabold">12 Core</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">Seeded in Phase 5 recommendation engine</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  <span>Configured Providers</span>
                  <Database className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                </CardDescription>
                <CardTitle className="font-display text-2xl font-extrabold">4 Adapters</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">Himalayas, Greenhouse, Lever, Adzuna</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  <span>RBAC Enforcement</span>
                  <Shield className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                </CardDescription>
                <CardTitle className="font-display text-xl font-extrabold">Server-Side</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">No public admin registration</p>
              </CardContent>
            </Card>
          </section>

          <Card>
            <CardHeader className="flex flex-row items-start justify-between gap-2">
              <div>
                <CardTitle>Student Interest by Career Track</CardTitle>
                <CardDescription>Visual analytics chart preview using sample counts</CardDescription>
              </div>
              <Badge variant="demo">Demo Data</Badge>
            </CardHeader>
            <CardContent>
              <CareerDemandBarChart data={DEMO_ADMIN_CAREER_DEMAND} />
            </CardContent>
          </Card>
        </>
      ) : null}

      {activeTab === "providers" ? (
        <Card>
          <CardHeader>
            <CardTitle>External Job Provider Registry Preview</CardTitle>
            <CardDescription>
              All external API calls remain strictly server-side behind Celery/Redis sync workers.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Provider</TableHead>
                  <TableHead>Adapter Module</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Cached Listings</TableHead>
                  <TableHead>Last Sync</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {DEMO_ADMIN_PROVIDERS.map((provider) => (
                  <TableRow key={provider.adapter}>
                    <TableCell className="font-medium">{provider.name}</TableCell>
                    <TableCell className="font-mono text-xs">{provider.adapter}</TableCell>
                    <TableCell>
                      <Badge variant="secondary">{provider.status}</Badge>
                    </TableCell>
                    <TableCell>{provider.listings}</TableCell>
                    <TableCell className="text-muted-foreground">{provider.lastSync}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      ) : null}

      {activeTab === "audit" ? (
        <EmptyState
          icon={<Activity className="h-6 w-6" aria-hidden="true" />}
          title="Immutable Audit Logs Activate in Phase 10"
          description="Admin catalog edits, role changes, and manual job sync triggers will be recorded append-only in PostgreSQL audit_logs."
          actionLabel="Return to Platform Overview"
          onAction={() => setActiveTab("overview")}
        />
      ) : null}
    </AppShell>
  );
}
