import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Database, Layers, Shield, Users } from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { CareerDemandBarChart } from "@/components/shared/Charts";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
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
import { ApiError, apiRequest } from "@/lib/api";
import { type AuthUser, useAuth } from "@/lib/auth";

export function AdminDashboardPage() {
  const [activeTab, setActiveTab] = React.useState("users");
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();

  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiRequest<AuthUser[]>("/users"),
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: "student" | "admin" }) =>
      apiRequest<AuthUser>(`/users/${userId}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
  });

  const users = usersQuery.data?.data ?? [];

  return (
    <AppShell title="Admin Operations Portal" mode="admin">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs
          value={activeTab}
          onValueChange={setActiveTab}
          items={[
            { id: "users", label: "User Accounts", count: users.length },
            { id: "overview", label: "Analytics Preview" },
            { id: "providers", label: "Job Providers", count: DEMO_ADMIN_PROVIDERS.length },
            { id: "audit", label: "Audit Log Shell" },
          ]}
        />
        <Button asChild variant="outline" size="sm">
          <Link to="/health">Inspect Live Backend Health</Link>
        </Button>
      </div>

      {activeTab === "users" ? (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle>User Account &amp; Role Management</CardTitle>
              <Badge variant="success">Live PostgreSQL RBAC</Badge>
            </div>
            <CardDescription>
              Protected by server-side RBAC. Only Super Administrators can switch accounts between{" "}
              <code>student</code> and <code>admin</code>.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {usersQuery.isPending ? (
              <LoadingState rows={4} />
            ) : usersQuery.isError ? (
              <ErrorState
                description={
                  usersQuery.error instanceof ApiError
                    ? usersQuery.error.message
                    : "Failed to load user accounts."
                }
                onRetry={() => void usersQuery.refetch()}
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Email</TableHead>
                    <TableHead>Role</TableHead>
                    <TableHead>Verified</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {users.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell className="font-medium">{u.email}</TableCell>
                      <TableCell>
                        <Badge variant={u.role === "student" ? "secondary" : "purple"}>
                          {u.role}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant={u.is_verified ? "success" : "warning"}>
                          {u.is_verified ? "Verified" : "Pending"}
                        </Badge>
                      </TableCell>
                      <TableCell>{u.is_active ? "Active" : "Inactive"}</TableCell>
                      <TableCell>
                        {currentUser?.role === "super_admin" &&
                        u.id !== currentUser.id &&
                        u.role !== "super_admin" ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={roleMutation.isPending}
                            onClick={() =>
                              roleMutation.mutate({
                                userId: u.id,
                                role: u.role === "student" ? "admin" : "student",
                              })
                            }
                          >
                            {u.role === "student" ? "Promote to Admin" : "Set Student"}
                          </Button>
                        ) : (
                          <span className="text-xs text-muted-foreground">—</span>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      ) : null}

      {activeTab === "overview" ? (
        <>
          <DemoBanner
            title="Platform Analytics Preview"
            description="Full multi-module platform analytics activate in Phase 10."
          />

          <section aria-label="Admin summary KPIs" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center justify-between">
                  <span>Registered Users (Live)</span>
                  <Users className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                </CardDescription>
                <CardTitle className="font-display text-2xl font-extrabold">
                  {users.length}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant="success">Live DB Count</Badge>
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
                <p className="text-xs text-muted-foreground">Seeded in Phase 5 engine</p>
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
                <CardTitle className="font-display text-xl font-extrabold">Active</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">Server-side verified</p>
              </CardContent>
            </Card>
          </section>

          <Card>
            <CardHeader className="flex flex-row items-start justify-between gap-2">
              <div>
                <CardTitle>Student Interest by Career Track</CardTitle>
                <CardDescription>Sample visualization preview (Demo Data)</CardDescription>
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
          actionLabel="Return to User Accounts"
          onAction={() => setActiveTab("users")}
        />
      ) : null}
    </AppShell>
  );
}
