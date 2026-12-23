import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bot,
  Briefcase,
  Building2,
  CheckCircle2,
  Database,
  Layers,
  Phone,
  Plus,
  RefreshCw,
  Shield,
  ShieldCheck,
  Users,
} from "lucide-react";
import * as React from "react";
import { useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { CareerDemandBarChart } from "@/components/shared/Charts";
import { AdminTpoOpportunitiesCard } from "@/components/admin/AdminTpoOpportunitiesCard";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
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
import { type AuthUser, type TpoApprovalStatus, useAuth } from "@/lib/auth";

interface AdminTpoItem {
  id: string;
  user_id: string;
  full_name: string;
  official_email: string;
  institution_name: string;
  department: string;
  designation: string;
  contact_number: string;
  approval_status: TpoApprovalStatus;
  is_verified: boolean;
  is_active: boolean;
  approved_at: string | null;
  rejection_reason: string | null;
  created_at: string;
}

interface AnalyticsOverview {
  total_users: number;
  total_students: number;
  verified_students: number;
  total_admins: number;
  total_tpos?: number;
  pending_tpo_approvals?: number;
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

const PERSONAL_WEBMAIL_DOMAINS = new Set([
  "gmail.com",
  "yahoo.com",
  "outlook.com",
  "hotmail.com",
  "live.com",
  "icloud.com",
  "proton.me",
  "protonmail.com",
]);

function isPersonalWebmail(email: string): boolean {
  const domain = email.split("@")[1]?.trim().toLowerCase() ?? "";
  return PERSONAL_WEBMAIL_DOMAINS.has(domain);
}

const VALID_ADMIN_TABS = new Set(["overview", "tpos", "users", "catalog", "providers", "audit"]);

export function AdminDashboardPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = VALID_ADMIN_TABS.has(searchParams.get("tab") ?? "")
    ? (searchParams.get("tab") as string)
    : "overview";
  const [activeTab, setActiveTabState] = React.useState(initialTab);
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();

  React.useEffect(() => {
    const nextTab = searchParams.get("tab");
    if (nextTab && VALID_ADMIN_TABS.has(nextTab)) {
      setActiveTabState(nextTab);
    }
  }, [searchParams]);

  const setActiveTab = (nextTab: string) => {
    setActiveTabState(nextTab);
    setSearchParams(nextTab === "overview" ? {} : { tab: nextTab });
  };

  const [reasonModalTarget, setReasonModalTarget] = React.useState<{
    tpo: AdminTpoItem;
    action: "rejected" | "suspended";
  } | null>(null);
  const [decisionReason, setDecisionReason] = React.useState("");

  const [skillName, setSkillName] = React.useState("");
  const [resourceTitle, setResourceTitle] = React.useState("");
  const [resourceUrl, setResourceUrl] = React.useState("");
  const [resourceProvider, setResourceProvider] = React.useState("");

  const [careerTitle, setCareerTitle] = React.useState("");
  const [careerDesc, setCareerDesc] = React.useState("");

  const [auditFilter, setAuditFilter] = React.useState("");
  const [inviteFullName, setInviteFullName] = React.useState("");
  const [inviteEmail, setInviteEmail] = React.useState("");
  const [inviteInstitution, setInviteInstitution] = React.useState("");
  const [inviteDepartment, setInviteDepartment] = React.useState("");
  const [inviteDesignation, setInviteDesignation] = React.useState("");
  const [inviteContact, setInviteContact] = React.useState("");
  const [invitePassword, setInvitePassword] = React.useState("");

  const tposQuery = useQuery({
    queryKey: ["admin-tpos"],
    queryFn: () => apiRequest<AdminTpoItem[]>("/admin/tpos"),
  });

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
    void queryClient.invalidateQueries({ queryKey: ["admin-tpos"] });
  };

  const tpoApprovalMutation = useMutation({
    mutationFn: ({
      tpoId,
      approvalStatus,
      rejectionReason,
    }: {
      tpoId: string;
      approvalStatus: "approved" | "rejected" | "suspended";
      rejectionReason?: string;
    }) =>
      apiRequest<AdminTpoItem>(`/admin/tpos/${tpoId}/approval`, {
        method: "PATCH",
        body: JSON.stringify({
          approval_status: approvalStatus,
          rejection_reason: rejectionReason ?? null,
        }),
      }),
    onSuccess: () => invalidateAdmin(),
  });

  const inviteTpoMutation = useMutation({
    mutationFn: () =>
      apiRequest<AdminTpoItem>("/admin/tpos/invite", {
        method: "POST",
        body: JSON.stringify({
          full_name: inviteFullName.trim(),
          official_email: inviteEmail.trim(),
          institution_name: inviteInstitution.trim(),
          department: inviteDepartment.trim(),
          designation: inviteDesignation.trim(),
          contact_number: inviteContact.trim(),
          temporary_password: invitePassword,
        }),
      }),
    onSuccess: () => {
      setInviteFullName("");
      setInviteEmail("");
      setInviteInstitution("");
      setInviteDepartment("");
      setInviteDesignation("");
      setInviteContact("");
      setInvitePassword("");
      invalidateAdmin();
    },
  });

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
  const tpos = tposQuery.data?.data ?? [];

  return (
    <AppShell title="Admin Operations Portal" mode="admin">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs
          value={activeTab}
          onValueChange={setActiveTab}
          items={[
            { id: "overview", label: "Overview Analytics" },
            { id: "tpos", label: "TPO Approvals", count: tpos.length },
            { id: "users", label: "Users & Students", count: users.length },
            { id: "catalog", label: "Content CRUD", count: careers.length + skills.length },
            { id: "providers", label: "Job Providers", count: jobSources.length },
            { id: "audit", label: "Audit Logs", count: auditLogs.length },
          ]}
        />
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
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <CardTitle className="flex items-center gap-2">
                      <Activity className="h-5 w-5 shrink-0 text-indigo-600" aria-hidden="true" />
                      Career Recommendation &amp; Roadmap Demand
                    </CardTitle>
                    <CardDescription>
                      Live counts derived from PostgreSQL recommendation items and student roadmaps
                    </CardDescription>
                  </div>
                  <Badge variant="success" className="shrink-0 whitespace-nowrap">
                    Live Database
                  </Badge>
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
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle>User Account &amp; Role Management</CardTitle>
                <Badge variant="success" className="shrink-0 whitespace-nowrap">
                  Live PostgreSQL RBAC
                </Badge>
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
                <>
                  <div className="space-y-3 md:hidden">
                    {users.map((u) => (
                      <div
                        key={u.id}
                        className="rounded-xl border border-border/80 bg-card/70 p-3.5 space-y-2.5"
                      >
                        <p className="break-all text-sm font-semibold text-foreground">{u.email}</p>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge variant={u.role === "student" ? "secondary" : "purple"}>
                            {u.role}
                          </Badge>
                          <Badge variant={u.is_verified ? "success" : "warning"}>
                            {u.is_verified ? "Verified" : "Pending"}
                          </Badge>
                          <Badge variant="outline">{u.is_active ? "Active" : "Inactive"}</Badge>
                        </div>
                        {currentUser?.role === "super_admin" &&
                        u.id !== currentUser.id &&
                        u.role !== "super_admin" ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            className="w-full"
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
                        ) : null}
                      </div>
                    ))}
                  </div>

                  <div className="hidden md:block">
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
                  </div>
                </>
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
                <div className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
                  {resources.map((r) => (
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
              <option value="tpo.approval_updated">tpo.approval_updated</option>
              <option value="tpo.invited">tpo.invited</option>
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

      {activeTab === "tpos" ? (
        <div className="space-y-6">
          <Card>
            <CardHeader className="space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Building2 className="h-5 w-5 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                    Institutional TPO Approval Queue
                  </CardTitle>
                  <CardDescription>
                    Verify and approve Training &amp; Placement Officers before they publish campus
                    opportunities
                  </CardDescription>
                </div>
                <Badge variant="outline" className="shrink-0">
                  Audited Workflow
                </Badge>
              </div>
              <div className="rounded-xl border border-blue-200/70 bg-blue-50/55 p-3 text-xs text-slate-700 dark:border-cyan-400/25 dark:bg-blue-500/10 dark:text-slate-200">
                <p className="mb-1.5 flex items-center gap-1.5 font-semibold text-foreground">
                  <ShieldCheck className="h-4 w-4 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                  Pre-Approval Verification Checklist
                </p>
                <ul className="list-disc space-y-1 pl-4">
                  <li>Confirm official institutional domain (or verify via the college placement directory &amp; phone below for free email domains).</li>
                  <li>Verify <strong>Email Verified</strong> is green before clicking <strong>Approve</strong>; record reasons on Reject/Suspend for <code>audit_logs</code>.</li>
                  <li>For vetted colleges, invite officers directly via <strong>Invite Pre-Approved Institutional TPO</strong> below.</li>
                </ul>
              </div>
            </CardHeader>
            <CardContent>
              {tpos.length === 0 ? (
                <EmptyState
                  icon={<Building2 className="h-6 w-6" aria-hidden="true" />}
                  title="No TPO registrations yet"
                  description="Institutional TPO requests and invited officers will appear here."
                />
              ) : (
                <>
                  <div className="space-y-3 md:hidden">
                    {tpos.map((tpo) => {
                      const personalEmail = isPersonalWebmail(tpo.official_email);
                      return (
                        <div
                          key={tpo.id}
                          className="space-y-2.5 rounded-xl border border-border/80 bg-card/70 p-3.5"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div className="min-w-0">
                              <p className="font-semibold text-foreground">{tpo.full_name}</p>
                              <p className="break-all text-xs text-muted-foreground">
                                {tpo.official_email}
                              </p>
                            </div>
                            <Badge
                              variant={
                                tpo.approval_status === "approved"
                                  ? "success"
                                  : tpo.approval_status === "pending"
                                    ? "demo"
                                    : "danger"
                              }
                              className="capitalize"
                            >
                              {tpo.approval_status}
                            </Badge>
                          </div>
                          <p className="text-xs text-foreground">
                            {tpo.institution_name} · {tpo.designation} ({tpo.department})
                          </p>
                          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                            <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            <span>{tpo.contact_number}</span>
                          </p>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Badge variant={tpo.is_verified ? "success" : "secondary"}>
                              {tpo.is_verified ? "Email Verified" : "Email Pending"}
                            </Badge>
                            <Badge variant={personalEmail ? "warning" : "default"}>
                              {personalEmail ? "Personal Email — Verify Phone" : "Institutional Domain"}
                            </Badge>
                          </div>
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
                            {tpo.approval_status !== "approved" ? (
                              <Button
                                size="sm"
                                variant="accent"
                                disabled={tpoApprovalMutation.isPending}
                                onClick={() =>
                                  tpoApprovalMutation.mutate({
                                    tpoId: tpo.id,
                                    approvalStatus: "approved",
                                  })
                                }
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                                Approve
                              </Button>
                            ) : null}
                            {tpo.approval_status === "pending" ? (
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={tpoApprovalMutation.isPending}
                                onClick={() => {
                                  setDecisionReason("Institutional verification declined by admin");
                                  setReasonModalTarget({ tpo, action: "rejected" });
                                }}
                              >
                                Reject
                              </Button>
                            ) : null}
                            {tpo.approval_status === "approved" ? (
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={tpoApprovalMutation.isPending}
                                onClick={() => {
                                  setDecisionReason("Suspended by platform administrator");
                                  setReasonModalTarget({ tpo, action: "suspended" });
                                }}
                              >
                                Suspend
                              </Button>
                            ) : null}
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <div className="hidden md:block">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Officer &amp; Domain</TableHead>
                          <TableHead>Institution &amp; Phone</TableHead>
                          <TableHead>Email Verified</TableHead>
                          <TableHead>Status</TableHead>
                          <TableHead className="text-right">Actions</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {tpos.map((tpo) => {
                          const personalEmail = isPersonalWebmail(tpo.official_email);
                          return (
                            <TableRow key={tpo.id}>
                              <TableCell>
                                <p className="font-medium text-foreground">{tpo.full_name}</p>
                                <p className="text-xs text-muted-foreground">{tpo.official_email}</p>
                                <Badge
                                  variant={personalEmail ? "warning" : "default"}
                                  className="mt-1 text-[10px]"
                                >
                                  {personalEmail ? "Personal Email — Verify Phone" : "Institutional Domain"}
                                </Badge>
                              </TableCell>
                              <TableCell>
                                <p className="font-medium">{tpo.institution_name}</p>
                                <p className="text-xs text-muted-foreground">
                                  {tpo.designation} · {tpo.department}
                                </p>
                                <p className="mt-0.5 text-xs text-muted-foreground">
                                  Tel: {tpo.contact_number}
                                </p>
                              </TableCell>
                              <TableCell>
                                <Badge variant={tpo.is_verified ? "success" : "secondary"}>
                                  {tpo.is_verified ? "Verified" : "Pending"}
                                </Badge>
                              </TableCell>
                              <TableCell>
                                <Badge
                                  variant={
                                    tpo.approval_status === "approved"
                                      ? "success"
                                      : tpo.approval_status === "pending"
                                        ? "demo"
                                        : "danger"
                                  }
                                  className="capitalize"
                                >
                                  {tpo.approval_status}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-right">
                                <div className="flex flex-wrap justify-end gap-1.5">
                                  {tpo.approval_status !== "approved" ? (
                                    <Button
                                      size="sm"
                                      variant="accent"
                                      disabled={tpoApprovalMutation.isPending}
                                      onClick={() =>
                                        tpoApprovalMutation.mutate({
                                          tpoId: tpo.id,
                                          approvalStatus: "approved",
                                        })
                                      }
                                    >
                                      Approve
                                    </Button>
                                  ) : null}
                                  {tpo.approval_status === "pending" ? (
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      disabled={tpoApprovalMutation.isPending}
                                      onClick={() => {
                                        setDecisionReason("Institutional verification declined by admin");
                                        setReasonModalTarget({ tpo, action: "rejected" });
                                      }}
                                    >
                                      Reject
                                    </Button>
                                  ) : null}
                                  {tpo.approval_status === "approved" ? (
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      disabled={tpoApprovalMutation.isPending}
                                      onClick={() => {
                                        setDecisionReason("Suspended by platform administrator");
                                        setReasonModalTarget({ tpo, action: "suspended" });
                                      }}
                                    >
                                      Suspend
                                    </Button>
                                  ) : null}
                                </div>
                              </TableCell>
                            </TableRow>
                          );
                        })}
                      </TableBody>
                    </Table>
                  </div>
                </>
              )}
            </CardContent>
          </Card>

          <Modal
            open={Boolean(reasonModalTarget)}
            onClose={() => setReasonModalTarget(null)}
            title={
              reasonModalTarget?.action === "rejected"
                ? "Reject TPO Registration"
                : "Suspend Approved TPO"
            }
            description={
              reasonModalTarget
                ? `Recorded in audit_logs for ${reasonModalTarget.tpo.full_name} (${reasonModalTarget.tpo.official_email})`
                : undefined
            }
            footer={
              <>
                <Button type="button" variant="outline" onClick={() => setReasonModalTarget(null)}>
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  disabled={tpoApprovalMutation.isPending || !decisionReason.trim()}
                  onClick={() => {
                    if (!reasonModalTarget) return;
                    tpoApprovalMutation.mutate(
                      {
                        tpoId: reasonModalTarget.tpo.id,
                        approvalStatus: reasonModalTarget.action,
                        rejectionReason: decisionReason.trim(),
                      },
                      { onSuccess: () => setReasonModalTarget(null) }
                    );
                  }}
                >
                  {tpoApprovalMutation.isPending
                    ? "Saving..."
                    : reasonModalTarget?.action === "rejected"
                      ? "Confirm Reject"
                      : "Confirm Suspend"}
                </Button>
              </>
            }
          >
            <div className="space-y-2">
              <Label htmlFor="tpo-audit-reason">Audit &amp; Notification Reason</Label>
              <Input
                id="tpo-audit-reason"
                value={decisionReason}
                onChange={(e) => setDecisionReason(e.target.value)}
                placeholder="Reason for rejecting or suspending this TPO account..."
              />
            </div>
          </Modal>

          <Card>
            <CardHeader>
              <CardTitle>Invite Pre-Approved Institutional TPO</CardTitle>
              <CardDescription>
                Create an institutional TPO account directly marked verified and approved
              </CardDescription>
            </CardHeader>
            <CardContent>
              {inviteTpoMutation.isError ? (
                <p className="mb-3 rounded-xl bg-red-50 px-3 py-2 text-xs text-red-900 dark:border dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
                  {inviteTpoMutation.error instanceof ApiError
                    ? inviteTpoMutation.error.message
                    : "Could not invite TPO account."}
                </p>
              ) : null}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  inviteTpoMutation.mutate();
                }}
                className="grid gap-3 sm:grid-cols-2"
              >
                <Input
                  placeholder="Officer full name"
                  value={inviteFullName}
                  onChange={(e) => setInviteFullName(e.target.value)}
                  required
                />
                <Input
                  type="email"
                  placeholder="Official email (e.g., tpo@college.edu)"
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  required
                />
                <Input
                  placeholder="College / Institution name"
                  value={inviteInstitution}
                  onChange={(e) => setInviteInstitution(e.target.value)}
                  required
                />
                <Input
                  placeholder="Department"
                  value={inviteDepartment}
                  onChange={(e) => setInviteDepartment(e.target.value)}
                  required
                />
                <Input
                  placeholder="Designation"
                  value={inviteDesignation}
                  onChange={(e) => setInviteDesignation(e.target.value)}
                  required
                />
                <Input
                  placeholder="Contact number (+91 ...)"
                  value={inviteContact}
                  onChange={(e) => setInviteContact(e.target.value)}
                  required
                />
                <Input
                  type="password"
                  placeholder="Temporary password (min 10 chars, uppercase + digit)"
                  value={invitePassword}
                  onChange={(e) => setInvitePassword(e.target.value)}
                  className="sm:col-span-2"
                  required
                />
                <div className="sm:col-span-2">
                  <Button type="submit" variant="accent" disabled={inviteTpoMutation.isPending}>
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    {inviteTpoMutation.isPending ? "Creating TPO..." : "Invite & Approve TPO"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <AdminTpoOpportunitiesCard />
        </div>
      ) : null}
    </AppShell>
  );
}
