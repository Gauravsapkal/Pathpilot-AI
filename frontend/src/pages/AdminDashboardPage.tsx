import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bot,
  Briefcase,
  Database,
  Layers,
  Plus,
  RefreshCw,
  Shield,
  Users,
} from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { CareerDemandBarChart } from "@/components/shared/Charts";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { type AuthUser, useAuth } from "@/lib/auth";

interface AnalyticsOverview {
  total_users: number;
  total_students: number;
  verified_students: number;
  total_admins: number;
  assessments_submitted: number;
  total_careers: number;
  total_skills: number;
  total_resources: number;
  total_projects: number;
  total_interview_questions: number;
  active_jobs_count: number;
  saved_jobs_count: number;
  applications_count: number;
  ai_conversations_count: number;
  ai_messages_count: number;
  ai_fallback_messages_count: number;
  resume_analyses_count: number;
  career_demand: Array<{ career: string; students: number; roadmaps: number }>;
}

interface StudentRosterItem {
  id: string;
  email: string;
  is_verified: boolean;
  is_active: boolean;
  ai_data_consent: boolean;
  education_level: string | null;
  profile_completion_pct: number;
  skill_count: number;
  created_at: string;
}

interface AdminSkill {
  id: string;
  slug: string;
  name: string;
  category: string;
  is_active: boolean;
}

interface AdminResource {
  id: string;
  title: string;
  url: string;
  provider: string;
  resource_type: string;
  difficulty: string;
  is_free: boolean;
  is_active: boolean;
}

interface AdminCareer {
  id: string;
  slug: string;
  title: string;
  category: string;
  min_education_level: string;
  is_active: boolean;
}

interface AdminJobSource {
  id: string;
  provider_key: string;
  display_name: string;
  is_enabled: boolean;
  config: Record<string, unknown>;
  attribution_text: string;
  rate_limit_rpm: number;
  health_status: string;
  last_sync_at: string | null;
}

interface AdminJobSyncLog {
  id: string;
  provider_key: string;
  status: string;
  fetched_count: number;
  inserted_count: number;
  updated_count: number;
  expired_count: number;
  error_summary: string | null;
  started_at: string;
}

interface AuditLogEntry {
  id: string;
  actor_email: string;
  action: string;
  resource_type: string;
  resource_id: string;
  changes: Record<string, unknown>;
  ip_hash: string | null;
  created_at: string;
}

export function AdminDashboardPage() {
  const [activeTab, setActiveTab] = React.useState("overview");
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();

  const [skillName, setSkillName] = React.useState("");
  const [resourceTitle, setResourceTitle] = React.useState("");
  const [resourceUrl, setResourceUrl] = React.useState("");
  const [resourceProvider, setResourceProvider] = React.useState("");

  const [careerTitle, setCareerTitle] = React.useState("");
  const [careerDesc, setCareerDesc] = React.useState("");

  const [auditFilter, setAuditFilter] = React.useState("");

  const analyticsQuery = useQuery({
    queryKey: ["admin-analytics"],
    queryFn: () => apiRequest<AnalyticsOverview>("/admin/analytics/overview"),
  });

  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiRequest<AuthUser[]>("/users"),
  });

  const studentsQuery = useQuery({
    queryKey: ["admin-students"],
    queryFn: () => apiRequest<{ items: StudentRosterItem[]; total: number }>("/admin/students"),
  });

  const careersQuery = useQuery({
    queryKey: ["admin-careers"],
    queryFn: () => apiRequest<AdminCareer[]>("/admin/careers"),
  });

  const skillsQuery = useQuery({
    queryKey: ["admin-skills"],
    queryFn: () => apiRequest<AdminSkill[]>("/admin/skills"),
  });

  const resourcesQuery = useQuery({
    queryKey: ["admin-resources"],
    queryFn: () => apiRequest<AdminResource[]>("/admin/resources"),
  });

  const jobSourcesQuery = useQuery({
    queryKey: ["admin-job-sources"],
    queryFn: () => apiRequest<AdminJobSource[]>("/admin/job-sources"),
  });

  const syncLogsQuery = useQuery({
    queryKey: ["admin-job-sync-logs"],
    queryFn: () => apiRequest<AdminJobSyncLog[]>("/admin/job-sync-logs"),
  });

  const auditLogsQuery = useQuery({
    queryKey: ["admin-audit-logs", auditFilter],
    queryFn: () => {
      const qs = auditFilter.trim() ? `?action=${encodeURIComponent(auditFilter.trim())}` : "";
      return apiRequest<AuditLogEntry[]>(`/admin/audit-logs${qs}`);
    },
  });

  const invalidateAdmin = () => {
    void queryClient.invalidateQueries({ queryKey: ["admin-analytics"] });
    void queryClient.invalidateQueries({ queryKey: ["admin-audit-logs"] });
  };

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: "student" | "admin" }) =>
      apiRequest<AuthUser>(`/admin/users/${userId}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-students"] });
      invalidateAdmin();
    },
  });

  const createSkillMutation = useMutation({
    mutationFn: () =>
      apiRequest<AdminSkill>("/admin/skills", {
        method: "POST",
        body: JSON.stringify({ name: skillName.trim(), category: "technical", aliases: [] }),
      }),
    onSuccess: () => {
      setSkillName("");
      void queryClient.invalidateQueries({ queryKey: ["admin-skills"] });
      invalidateAdmin();
    },
  });

  const createCareerMutation = useMutation({
    mutationFn: () =>
      apiRequest<AdminCareer>("/admin/careers", {
        method: "POST",
        body: JSON.stringify({
          title: careerTitle.trim(),
          category: "software",
          description: careerDesc.trim(),
        }),
      }),
    onSuccess: () => {
      setCareerTitle("");
      setCareerDesc("");
      void queryClient.invalidateQueries({ queryKey: ["admin-careers"] });
      invalidateAdmin();
    },
  });

  const createResourceMutation = useMutation({
    mutationFn: () =>
      apiRequest<AdminResource>("/admin/resources", {
        method: "POST",
        body: JSON.stringify({
          title: resourceTitle.trim(),
          url: resourceUrl.trim(),
          provider: resourceProvider.trim(),
          resource_type: "docs",
          difficulty: "beginner",
          is_free: true,
        }),
      }),
    onSuccess: () => {
      setResourceTitle("");
      setResourceUrl("");
      setResourceProvider("");
      void queryClient.invalidateQueries({ queryKey: ["admin-resources"] });
      invalidateAdmin();
    },
  });

  const toggleSourceMutation = useMutation({
    mutationFn: ({ providerKey, isEnabled }: { providerKey: string; isEnabled: boolean }) =>
      apiRequest<AdminJobSource>(`/admin/job-sources/${providerKey}`, {
        method: "PATCH",
        body: JSON.stringify({ is_enabled: isEnabled }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-job-sources"] });
      invalidateAdmin();
    },
  });

  const syncSourceMutation = useMutation({
    mutationFn: (providerKey: string) =>
      apiRequest<AdminJobSyncLog>(`/admin/job-sources/${providerKey}/sync`, {
        method: "POST",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-job-sources"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-job-sync-logs"] });
      invalidateAdmin();
    },
  });

  const analytics = analyticsQuery.data?.data;
  const users = usersQuery.data?.data ?? [];
  const students = studentsQuery.data?.data.items ?? [];
  const careers = careersQuery.data?.data ?? [];
  const skills = skillsQuery.data?.data ?? [];
  const resources = resourcesQuery.data?.data ?? [];
  const jobSources = jobSourcesQuery.data?.data ?? [];
  const syncLogs = syncLogsQuery.data?.data ?? [];
  const auditLogs = auditLogsQuery.data?.data ?? [];

  return (
    <AppShell title="Admin Operations Portal" mode="admin">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs
          value={activeTab}
          onValueChange={setActiveTab}
          items={[
            { id: "overview", label: "Overview Analytics" },
            { id: "users", label: "Users & Students", count: users.length },
            { id: "catalog", label: "Content CRUD", count: careers.length + skills.length },
            { id: "providers", label: "Job Providers", count: jobSources.length },
            { id: "audit", label: "Audit Logs", count: auditLogs.length },
          ]}
        />
        <Button asChild variant="outline" size="sm">
          <Link to="/health">Inspect Backend Health</Link>
        </Button>
      </div>

      {activeTab === "overview" ? (
        analyticsQuery.isPending ? (
          <LoadingState rows={4} />
        ) : analyticsQuery.isError ? (
          <ErrorState
            description={
              analyticsQuery.error instanceof ApiError
                ? analyticsQuery.error.message
                : "Could not load platform analytics."
            }
            onRetry={() => void analyticsQuery.refetch()}
          />
        ) : analytics ? (
          <div className="space-y-6">
            <section
              aria-label="Live platform metrics"
              className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
            >
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="flex items-center justify-between">
                    <span>Verified Students</span>
                    <Users className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  </CardDescription>
                  <CardTitle className="font-display text-2xl font-extrabold">
                    {analytics.verified_students} / {analytics.total_students}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs text-muted-foreground">
                    {analytics.assessments_submitted} assessments submitted
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="flex items-center justify-between">
                    <span>Curated Content</span>
                    <Layers className="h-4 w-4 text-purple-600" aria-hidden="true" />
                  </CardDescription>
                  <CardTitle className="font-display text-2xl font-extrabold">
                    {analytics.total_careers} Careers · {analytics.total_skills} Skills
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs text-muted-foreground">
                    {analytics.total_projects} projects · {analytics.total_interview_questions}{" "}
                    questions
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="flex items-center justify-between">
                    <span>Job Discovery &amp; Tracker</span>
                    <Briefcase className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  </CardDescription>
                  <CardTitle className="font-display text-2xl font-extrabold">
                    {analytics.active_jobs_count} Active Jobs
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs text-muted-foreground">
                    {analytics.saved_jobs_count} saved · {analytics.applications_count} applications
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="flex items-center justify-between">
                    <span>AI Assistant &amp; Resumes</span>
                    <Bot className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  </CardDescription>
                  <CardTitle className="font-display text-2xl font-extrabold">
                    {analytics.ai_messages_count} AI Replies
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs text-muted-foreground">
                    {analytics.ai_fallback_messages_count} rules fallback ·{" "}
                    {analytics.resume_analyses_count} resumes analyzed
                  </p>
                </CardContent>
              </Card>
            </section>

            <Card>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <CardTitle className="flex items-center gap-2">
                      <Activity className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                      Career Recommendation &amp; Roadmap Demand
                    </CardTitle>
                    <CardDescription>
                      Live counts derived from PostgreSQL recommendation items and student roadmaps
                    </CardDescription>
                  </div>
                  <Badge variant="success">Live Database</Badge>
                </div>
              </CardHeader>
              <CardContent>
                <CareerDemandBarChart
                  data={analytics.career_demand.map((d) => ({
                    career: d.career,
                    students: d.students + d.roadmaps,
                  }))}
                />
              </CardContent>
            </Card>
          </div>
        ) : null
      ) : null}

      {activeTab === "users" ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle>User Account &amp; Role Management</CardTitle>
                <Badge variant="success">Live PostgreSQL RBAC</Badge>
              </div>
              <CardDescription>
                Server-side RBAC. Only Super Administrators can promote or demote between{" "}
                <code>student</code> and <code>admin</code>; every change logs to{" "}
                <code>audit_logs</code>.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {usersQuery.isPending ? (
                <LoadingState rows={4} />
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

          <Card>
            <CardHeader>
              <CardTitle>Student Readiness Roster (Minimized PII)</CardTitle>
              <CardDescription>
                Profile completion, education tier, and AI consent summary for registered students
              </CardDescription>
            </CardHeader>
            <CardContent>
              {students.length === 0 ? (
                <EmptyState
                  icon={<Users className="h-6 w-6" aria-hidden="true" />}
                  title="No students registered yet"
                  description="Student accounts will appear here after registration."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Email</TableHead>
                      <TableHead>Education Tier</TableHead>
                      <TableHead>Profile %</TableHead>
                      <TableHead>Skills</TableHead>
                      <TableHead>AI Consent</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {students.map((st) => (
                      <TableRow key={st.id}>
                        <TableCell className="font-medium">{st.email}</TableCell>
                        <TableCell className="capitalize">
                          {(st.education_level ?? "—").replace("_", " ")}
                        </TableCell>
                        <TableCell>{st.profile_completion_pct}%</TableCell>
                        <TableCell>{st.skill_count}</TableCell>
                        <TableCell>
                          <Badge variant={st.ai_data_consent ? "success" : "secondary"}>
                            {st.ai_data_consent ? "Opted In" : "Off"}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>
      ) : null}

      {activeTab === "catalog" ? (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Add Canonical Skill</CardTitle>
                <CardDescription>
                  Skills immediately become available in profiles, roadmaps, and resume analysis
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (skillName.trim()) createSkillMutation.mutate();
                  }}
                  className="flex gap-2"
                >
                  <Label htmlFor="admin-skill-name" className="sr-only">
                    Skill name
                  </Label>
                  <Input
                    id="admin-skill-name"
                    placeholder="e.g., GraphQL"
                    value={skillName}
                    onChange={(e) => setSkillName(e.target.value)}
                  />
                  <Button type="submit" variant="accent" disabled={createSkillMutation.isPending}>
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    Add Skill
                  </Button>
                </form>
                <div className="flex flex-wrap gap-1.5">
                  {skills.map((sk) => (
                    <Badge key={sk.id} variant="outline">
                      {sk.name}
                    </Badge>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Add Curated Learning Resource</CardTitle>
                <CardDescription>
                  Persisted in <code>learning_resources</code> and logged to audit trail
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (resourceTitle.trim() && resourceUrl.trim() && resourceProvider.trim()) {
                      createResourceMutation.mutate();
                    }
                  }}
                  className="space-y-2.5"
                >
                  <Input
                    aria-label="Resource title"
                    placeholder="Resource title (e.g., FastAPI Tutorial)"
                    value={resourceTitle}
                    onChange={(e) => setResourceTitle(e.target.value)}
                  />
                  <div className="grid gap-2 sm:grid-cols-2">
                    <Input
                      aria-label="Resource URL"
                      placeholder="https://..."
                      value={resourceUrl}
                      onChange={(e) => setResourceUrl(e.target.value)}
                    />
                    <Input
                      aria-label="Resource provider"
                      placeholder="Provider (e.g., Official Docs)"
                      value={resourceProvider}
                      onChange={(e) => setResourceProvider(e.target.value)}
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="accent"
                    disabled={createResourceMutation.isPending}
                  >
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    Add Resource
                  </Button>
                </form>
                <div className="space-y-1.5">
                  {resources.slice(0, 5).map((r) => (
                    <div
                      key={r.id}
                      className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-xs"
                    >
                      <span className="font-medium text-foreground">{r.title}</span>
                      <Badge variant="secondary">{r.provider}</Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Career Catalogue ({careers.length})</CardTitle>
              <CardDescription>Add or inspect career definitions in PostgreSQL</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (careerTitle.trim().length >= 2 && careerDesc.trim().length >= 10) {
                    createCareerMutation.mutate();
                  }
                }}
                className="grid gap-2 sm:grid-cols-12"
              >
                <Input
                  aria-label="Career title"
                  className="sm:col-span-4"
                  placeholder="New Career Title"
                  value={careerTitle}
                  onChange={(e) => setCareerTitle(e.target.value)}
                />
                <Input
                  aria-label="Career description"
                  className="sm:col-span-6"
                  placeholder="Brief role summary (min 10 characters)"
                  value={careerDesc}
                  onChange={(e) => setCareerDesc(e.target.value)}
                />
                <Button
                  type="submit"
                  variant="outline"
                  className="sm:col-span-2"
                  disabled={createCareerMutation.isPending}
                >
                  Add Career
                </Button>
              </form>

              <div className="flex flex-wrap gap-2">
                {careers.map((c) => (
                  <Badge key={c.id} variant={c.is_active ? "purple" : "secondary"}>
                    {c.title}
                  </Badge>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {activeTab === "providers" ? (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Database className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                    External Job Provider Registry
                  </CardTitle>
                  <CardDescription>
                    Enable/disable server-side adapters and trigger audited background sync runs
                  </CardDescription>
                </div>
                <Badge variant="success">Live Registry</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {jobSources.map((src) => (
                <div
                  key={src.id}
                  className="flex flex-col justify-between gap-3 rounded-xl border border-border p-4 sm:flex-row sm:items-center"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-foreground">{src.display_name}</span>
                      <Badge variant={src.is_enabled ? "success" : "secondary"}>
                        {src.is_enabled ? "Enabled" : "Disabled"}
                      </Badge>
                      <Badge variant="outline">{src.health_status}</Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {src.attribution_text} · Rate limit: {src.rate_limit_rpm} rpm
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={toggleSourceMutation.isPending}
                      onClick={() =>
                        toggleSourceMutation.mutate({
                          providerKey: src.provider_key,
                          isEnabled: !src.is_enabled,
                        })
                      }
                    >
                      {src.is_enabled ? "Disable" : "Enable"}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="accent"
                      disabled={syncSourceMutation.isPending}
                      onClick={() => syncSourceMutation.mutate(src.provider_key)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                      Sync Now
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Recent Job Sync Logs</CardTitle>
            </CardHeader>
            <CardContent>
              {syncLogs.length === 0 ? (
                <p className="text-sm text-muted-foreground">No job sync runs recorded yet.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Provider</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Fetched</TableHead>
                      <TableHead>Inserted</TableHead>
                      <TableHead>Updated</TableHead>
                      <TableHead>Started</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {syncLogs.slice(0, 12).map((log) => (
                      <TableRow key={log.id}>
                        <TableCell className="font-medium capitalize">{log.provider_key}</TableCell>
                        <TableCell>
                          <Badge variant={log.status === "success" ? "success" : "warning"}>
                            {log.status}
                          </Badge>
                        </TableCell>
                        <TableCell>{log.fetched_count}</TableCell>
                        <TableCell>{log.inserted_count}</TableCell>
                        <TableCell>{log.updated_count}</TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {new Date(log.started_at).toLocaleString()}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>
      ) : null}

      {activeTab === "audit" ? (
        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Immutable Administrative Audit Trail
              </CardTitle>
              <CardDescription>
                Append-only log of role changes, catalog edits, provider configs, and sync runs
              </CardDescription>
            </div>
            <Select
              aria-label="Filter audit action"
              value={auditFilter}
              onChange={(e) => setAuditFilter(e.target.value)}
              className="w-56"
            >
              <option value="">All Actions</option>
              <option value="user.role_updated">user.role_updated</option>
              <option value="skill.created">skill.created</option>
              <option value="career.created">career.created</option>
              <option value="resource.created">resource.created</option>
              <option value="job_source.updated">job_source.updated</option>
              <option value="job_source.synced">job_source.synced</option>
            </Select>
          </CardHeader>
          <CardContent>
            {auditLogs.length === 0 ? (
              <EmptyState
                icon={<Shield className="h-6 w-6" aria-hidden="true" />}
                title="No audit events match filter"
                description="Administrative mutations record immutable entries here."
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Actor</TableHead>
                    <TableHead>Action</TableHead>
                    <TableHead>Resource</TableHead>
                    <TableHead>Details</TableHead>
                    <TableHead>Time</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {auditLogs.map((entry) => (
                    <TableRow key={entry.id}>
                      <TableCell className="font-medium">{entry.actor_email}</TableCell>
                      <TableCell>
                        <Badge variant="purple">{entry.action}</Badge>
                      </TableCell>
                      <TableCell className="text-xs">
                        {entry.resource_type}:{entry.resource_id.slice(0, 12)}
                      </TableCell>
                      <TableCell className="max-w-xs truncate text-xs text-muted-foreground">
                        {JSON.stringify(entry.changes)}
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {new Date(entry.created_at).toLocaleString()}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      ) : null}
    </AppShell>
  );
}
