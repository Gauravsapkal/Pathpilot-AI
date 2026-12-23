import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Briefcase,
  Building2,
  CheckCircle2,
  Clock,
  Edit3,
  ExternalLink,
  FilePlus2,
  FileSpreadsheet,
  GraduationCap,
  Lock,
  MousePointerClick,
  Plus,
  Send,
  ShieldAlert,
  Trash2,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { TpoPerformanceBarChart } from "@/components/shared/Charts";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { TpoOpportunityManageModal } from "@/components/tpo/TpoOpportunityManageModal";
import {
  TPOOpportunityFormPayload,
  TPOOpportunityItem,
  TpoOpportunityModal,
} from "@/components/tpo/TpoOpportunityModal";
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
import { ApiError, apiRequest, fetchWithAuth } from "@/lib/api";

interface TPOProfile {
  id: string;
  user_id: string;
  full_name: string;
  official_email: string;
  institution_name: string;
  department: string;
  designation: string;
  contact_number: string;
  approval_status: "pending" | "approved" | "rejected" | "suspended";
  approved_at?: string | null;
  rejection_reason?: string | null;
}

interface TPODashboardData {
  approval_status: TPOProfile["approval_status"];
  institution_name: string;
  metrics: {
    total_published: number;
    active_jobs: number;
    active_internships: number;
    draft_count: number;
    closed_count: number;
    expired_count: number;
    total_applications: number;
    total_views: number;
    total_external_clicks: number;
  };
  performance: Array<{
    id: string;
    title: string;
    company: string;
    opportunity_type: string;
    opportunity_status: string;
    views_count: number;
    saved_count: number;
    applications_count: number;
    external_apply_clicks: number;
    deadline_at: string | null;
  }>;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_id: string;
    details: string;
    created_at: string;
  }>;
}

const APPROVAL_BADGE: Record<
  TPOProfile["approval_status"],
  "warning" | "success" | "danger" | "secondary"
> = {
  pending: "warning",
  approved: "success",
  rejected: "danger",
  suspended: "danger",
};

const OPP_STATUS_BADGE: Record<
  TPOOpportunityItem["opportunity_status"],
  "secondary" | "success" | "warning" | "danger"
> = {
  draft: "secondary",
  published: "success",
  closed: "warning",
  expired: "danger",
};

export function TpoDashboardPage() {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const tabParam = searchParams.get("tab");
  const initialTab =
    tabParam === "overview" || tabParam === "opportunities" || tabParam === "profile"
      ? tabParam
      : "all";
  const [activeTab, setActiveTabState] = useState(initialTab);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");

  useEffect(() => {
    const next =
      tabParam === "overview" || tabParam === "opportunities" || tabParam === "profile"
        ? tabParam
        : "all";
    setActiveTabState(next);
  }, [tabParam]);

  const setActiveTab = (nextTab: string) => {
    setActiveTabState(nextTab);
    setSearchParams(nextTab === "all" ? {} : { tab: nextTab });
  };

  const [modalOpen, setModalOpen] = useState(false);
  const [editingOpp, setEditingOpp] = useState<TPOOpportunityItem | null>(null);
  const [managingOpp, setManagingOpp] = useState<TPOOpportunityItem | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<TPOOpportunityItem | null>(null);
  const [actionFeedback, setActionFeedback] = useState<string | null>(null);
  const [downloadingOppId, setDownloadingOppId] = useState<string | null>(null);

  const handleDownloadExcel = async (opp: TPOOpportunityItem) => {
    setActionFeedback(null);
    setDownloadingOppId(opp.id);
    try {
      const resp = await fetchWithAuth(
        `/tpo/opportunities/${opp.id}/applicants/export?format=xlsx`,
        { accept: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }
      );
      if (!resp.ok) {
        throw new Error(`Could not download Excel sheet (HTTP ${resp.status})`);
      }
      const blob = await resp.blob();
      const disposition = resp.headers.get("content-disposition") || "";
      const filenameMatch = disposition.match(/filename="?([^"]+)"?/i);
      const slug = `${opp.company}_${opp.title}`
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "")
        .slice(0, 48);
      const downloadName = filenameMatch?.[1] || `applicants_${slug || opp.id.slice(0, 8)}.xlsx`;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = downloadName;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setActionFeedback(
        `Downloaded Excel roster (${opp.applications_count} applicant${
          opp.applications_count === 1 ? "" : "s"
        }) for ${opp.title}.`
      );
    } catch (err) {
      setActionFeedback(
        err instanceof Error ? err.message : "Could not download applicants Excel sheet."
      );
    } finally {
      setDownloadingOppId(null);
    }
  };

  // Institutional profile form state
  const [fullName, setFullName] = useState("");
  const [institutionName, setInstitutionName] = useState("");
  const [department, setDepartment] = useState("");
  const [designation, setDesignation] = useState("");
  const [contactNumber, setContactNumber] = useState("");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const profileQuery = useQuery({
    queryKey: ["tpo", "profile"],
    queryFn: () => apiRequest<TPOProfile>("/tpo/profile/me"),
  });

  const dashboardQuery = useQuery({
    queryKey: ["tpo", "dashboard"],
    queryFn: () => apiRequest<TPODashboardData>("/tpo/dashboard"),
  });

  const opportunitiesQuery = useQuery({
    queryKey: ["tpo", "opportunities", statusFilter, typeFilter, searchQuery],
    queryFn: () => {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (typeFilter) params.set("opportunity_type", typeFilter);
      if (searchQuery.trim()) params.set("q", searchQuery.trim());
      const qs = params.toString();
      return apiRequest<TPOOpportunityItem[]>(`/tpo/opportunities${qs ? `?${qs}` : ""}`);
    },
  });

  const profile = profileQuery.data?.data;
  const dashboard = dashboardQuery.data?.data;
  const opportunities = opportunitiesQuery.data?.data ?? [];
  const isApproved = profile?.approval_status === "approved";

  useEffect(() => {
    if (!profile) return;
    setFullName(profile.full_name);
    setInstitutionName(profile.institution_name);
    setDepartment(profile.department);
    setDesignation(profile.designation);
    setContactNumber(profile.contact_number);
  }, [profile]);

  const invalidateTpoQueries = () => {
    void queryClient.invalidateQueries({ queryKey: ["tpo", "dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["tpo", "opportunities"] });
  };

  const updateProfileMutation = useMutation({
    mutationFn: () =>
      apiRequest<TPOProfile>("/tpo/profile/me", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName.trim(),
          institution_name: institutionName.trim(),
          department: department.trim(),
          designation: designation.trim(),
          contact_number: contactNumber.trim(),
        }),
      }),
    onSuccess: () => {
      setSavedNotice("TPO profile updated cleanly.");
      void queryClient.invalidateQueries({ queryKey: ["tpo", "profile"] });
      void queryClient.invalidateQueries({ queryKey: ["tpo", "dashboard"] });
    },
  });

  const saveOpportunityMutation = useMutation({
    mutationFn: (payload: TPOOpportunityFormPayload) => {
      if (editingOpp) {
        const { publish_immediately: _ignored, ...updateBody } = payload;
        void _ignored;
        return apiRequest<TPOOpportunityItem>(`/tpo/opportunities/${editingOpp.id}`, {
          method: "PATCH",
          body: JSON.stringify(updateBody),
        });
      }
      return apiRequest<TPOOpportunityItem>("/tpo/opportunities", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    onSuccess: (res) => {
      setModalOpen(false);
      setEditingOpp(null);
      setActionFeedback(
        `Saved "${res.data.title}" (${res.data.opportunity_status.toUpperCase()}).`
      );
      invalidateTpoQueries();
    },
  });

  const publishMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<TPOOpportunityItem>(`/tpo/opportunities/${id}/publish`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      setActionFeedback(`Published "${res.data.title}" to the student portal.`);
      invalidateTpoQueries();
    },
  });

  const closeMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<TPOOpportunityItem>(`/tpo/opportunities/${id}/close`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      setActionFeedback(`Closed "${res.data.title}".`);
      invalidateTpoQueries();
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ message: string }>(`/tpo/opportunities/${id}`, {
        method: "DELETE",
      }),
    onSuccess: () => {
      setDeleteTarget(null);
      setActionFeedback("Opportunity deleted.");
      invalidateTpoQueries();
    },
  });

  if (profileQuery.isPending || dashboardQuery.isPending) {
    return (
      <AppShell title="TPO Placement Portal" mode="tpo">
        <LoadingState rows={4} />
      </AppShell>
    );
  }

  if (profileQuery.isError || !profile) {
    return (
      <AppShell title="TPO Placement Portal" mode="tpo">
        <ErrorState
          description={
            profileQuery.error instanceof ApiError
              ? profileQuery.error.message
              : "Could not load your TPO placement profile."
          }
          onRetry={() => void profileQuery.refetch()}
        />
      </AppShell>
    );
  }

  const metrics = dashboard?.metrics ?? {
    total_published: 0,
    active_jobs: 0,
    active_internships: 0,
    draft_count: 0,
    closed_count: 0,
    expired_count: 0,
    total_applications: 0,
    total_views: 0,
    total_external_clicks: 0,
  };

  const chartData = (dashboard?.performance ?? []).slice(0, 6).map((row) => ({
    label: row.title.length > 18 ? `${row.title.slice(0, 16)}..` : row.title,
    views: row.views_count,
    applications: row.applications_count,
    externalClicks: row.external_apply_clicks,
    saves: row.saved_count,
  }));

  const openCreateModal = () => {
    setEditingOpp(null);
    saveOpportunityMutation.reset();
    setModalOpen(true);
  };

  const openEditModal = (opp: TPOOpportunityItem) => {
    setEditingOpp(opp);
    saveOpportunityMutation.reset();
    setModalOpen(true);
  };

  return (
    <AppShell title="TPO Placement Portal" mode="tpo">
      <div className="space-y-6">
        {!isApproved ? (
          <Card className="border-amber-200/80 bg-amber-50/75 dark:border-amber-400/30 dark:bg-amber-500/10">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <ShieldAlert className="h-5 w-5 text-amber-700 dark:text-amber-300" aria-hidden="true" />
                  <div>
                    <CardTitle className="text-amber-950 dark:text-amber-100">
                      {profile.approval_status === "pending"
                        ? "Pending Administrator Approval"
                        : `Institutional Approval Status: ${profile.approval_status.toUpperCase()}`}
                    </CardTitle>
                    <CardDescription className="text-amber-900 dark:text-amber-200/90">
                      {profile.approval_status === "pending"
                        ? "Your TPO account is awaiting approval. Verify your email, then have a PathPilot Administrator sign in to /admin -> TPO Approvals and click Approve to unlock campus opportunity publishing."
                        : profile.rejection_reason ||
                          "Your TPO publishing privileges are currently paused. Contact an administrator."}
                    </CardDescription>
                  </div>
                </div>
                <Badge variant={APPROVAL_BADGE[profile.approval_status]}>
                  {profile.approval_status}
                </Badge>
              </div>
            </CardHeader>
          </Card>
        ) : (
          <Card className="border-cyan-200/80 bg-gradient-to-r from-blue-50/85 via-cyan-50/70 to-emerald-50/65 dark:border-cyan-400/25 dark:from-blue-950/50 dark:via-slate-900/70 dark:to-cyan-950/40">
            <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-3">
                <CheckCircle2 className="h-5 w-5 text-emerald-700 dark:text-cyan-300" aria-hidden="true" />
                <div>
                  <CardTitle className="text-slate-900 dark:text-cyan-100">
                    Institutional TPO Account Approved — {profile.institution_name}
                  </CardTitle>
                  <CardDescription className="text-slate-700 dark:text-slate-300">
                    Signed in as {profile.full_name} ({profile.designation}) •{" "}
                    {profile.department}
                  </CardDescription>
                </div>
              </div>
              <Button variant="accent" onClick={openCreateModal}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Post Opportunity
              </Button>
            </CardHeader>
          </Card>
        )}

        {actionFeedback ? (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200">
            {actionFeedback}
          </div>
        ) : null}

        {(publishMutation.isError || closeMutation.isError || deleteMutation.isError) ? (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
            {((publishMutation.error || closeMutation.error || deleteMutation.error) instanceof
            ApiError
              ? (publishMutation.error || closeMutation.error || deleteMutation.error)?.message
              : "Opportunity workflow action failed.")}
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <Tabs
            value={activeTab}
            onValueChange={setActiveTab}
            items={[
              { id: "all", label: "All Workspace" },
              { id: "overview", label: "Metrics & Analytics" },
              { id: "opportunities", label: "Manage Opportunities", count: opportunities.length },
              { id: "profile", label: "Institutional Profile" },
            ]}
          />
          {activeTab === "opportunities" && isApproved ? (
            <Button variant="accent" size="sm" onClick={openCreateModal}>
              <FilePlus2 className="h-4 w-4" aria-hidden="true" />
              New Draft / Opportunity
            </Button>
          ) : null}
        </div>

        {activeTab === "all" || activeTab === "overview" ? (
          <div className="space-y-6">
            <section
              aria-label="Placement Cell Metrics"
              className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
            >
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription>Published</CardDescription>
                  <CardTitle className="flex items-center justify-between text-2xl">
                    <span>{metrics.total_published}</span>
                    <Send className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  </CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription>Active Jobs</CardDescription>
                  <CardTitle className="flex items-center justify-between text-2xl">
                    <span>{metrics.active_jobs}</span>
                    <Briefcase className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  </CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription>Active Internships</CardDescription>
                  <CardTitle className="flex items-center justify-between text-2xl">
                    <span>{metrics.active_internships}</span>
                    <GraduationCap className="h-4 w-4 text-sky-600" aria-hidden="true" />
                  </CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription>Drafts</CardDescription>
                  <CardTitle className="flex items-center justify-between text-2xl">
                    <span>{metrics.draft_count}</span>
                    <Edit3 className="h-4 w-4 text-slate-500" aria-hidden="true" />
                  </CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription>Expired / Closed</CardDescription>
                  <CardTitle className="flex items-center justify-between text-2xl">
                    <span>{metrics.expired_count + metrics.closed_count}</span>
                    <Clock className="h-4 w-4 text-amber-600" aria-hidden="true" />
                  </CardTitle>
                </CardHeader>
              </Card>
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription>Applications / Clicks</CardDescription>
                  <CardTitle className="flex items-center justify-between text-2xl">
                    <span>
                      {metrics.total_applications} / {metrics.total_external_clicks}
                    </span>
                    <MousePointerClick className="h-4 w-4 text-purple-600" aria-hidden="true" />
                  </CardTitle>
                </CardHeader>
              </Card>
            </section>

            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <CardHeader>
                  <CardTitle>Opportunity Performance Overview</CardTitle>
                  <CardDescription>
                    Live student views ({metrics.total_views} total), external apply clicks, and
                    applications per drive
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {chartData.length === 0 ? (
                    <EmptyState
                      title="No placement drives recorded yet"
                      description="Create and publish an opportunity to track live student engagement and applications."
                      actionLabel={isApproved ? "Create First Opportunity" : undefined}
                      onAction={isApproved ? openCreateModal : undefined}
                    />
                  ) : (
                    <TpoPerformanceBarChart data={chartData} />
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Recent Activity</CardTitle>
                  <CardDescription>Latest placement cell actions & audits</CardDescription>
                </CardHeader>
                <CardContent>
                  {(dashboard?.recent_activity ?? []).length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      No recent activity logged for your placement cell yet.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {(dashboard?.recent_activity ?? []).map((item) => (
                        <li
                          key={item.id}
                          className="rounded-xl border border-border/80 bg-muted/20 p-3 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="min-w-0 font-semibold text-foreground">{item.action}</span>
                            <span className="shrink-0 text-[11px] text-muted-foreground">
                              {new Date(item.created_at).toLocaleDateString()}
                            </span>
                          </div>
                          <p className="mt-1 text-muted-foreground">{item.details}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        ) : null}

        {activeTab === "all" || activeTab === "opportunities" ? (
          <Card>
            <CardHeader className="space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle>Campus Opportunities</CardTitle>
                  <CardDescription>
                    Draft, review, publish, close, and monitor institutional placement opportunities
                  </CardDescription>
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <Input
                  aria-label="Search opportunities"
                  placeholder="Search by job title, company, or location..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                <Select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="">All Statuses</option>
                  <option value="draft">Draft</option>
                  <option value="published">Published</option>
                  <option value="closed">Closed</option>
                  <option value="expired">Expired</option>
                </Select>
                <Select
                  aria-label="Filter by opportunity type"
                  value={typeFilter}
                  onChange={(e) => setTypeFilter(e.target.value)}
                >
                  <option value="">All Types</option>
                  <option value="full_time">Full-time Job</option>
                  <option value="internship">Internship</option>
                  <option value="part_time">Part-time Job</option>
                  <option value="apprenticeship">Apprenticeship</option>
                  <option value="graduate_trainee">Graduate Trainee</option>
                  <option value="placement_drive">Placement Drive</option>
                </Select>
              </div>
            </CardHeader>
            <CardContent>
              {opportunitiesQuery.isPending ? (
                <LoadingState rows={3} />
              ) : opportunitiesQuery.isError ? (
                <ErrorState
                  description={
                    opportunitiesQuery.error instanceof ApiError
                      ? opportunitiesQuery.error.message
                      : "Could not load your institutional opportunities."
                  }
                  onRetry={() => void opportunitiesQuery.refetch()}
                />
              ) : opportunities.length === 0 ? (
                <EmptyState
                  title="No opportunities match this filter"
                  description="Draft a new campus job, internship, or placement drive to publish for students."
                  actionLabel={isApproved ? "Create Opportunity" : undefined}
                  onAction={isApproved ? openCreateModal : undefined}
                />
              ) : (
                <>
                  <div className="space-y-3 md:hidden">
                    {opportunities.map((opp) => (
                      <div
                        key={opp.id}
                        className="rounded-xl border border-border/80 bg-card/70 p-3.5 space-y-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="font-semibold text-foreground">{opp.title}</p>
                            <p className="text-xs text-muted-foreground">
                              {opp.company} • {opp.location}
                              {opp.compensation_label ? ` • ${opp.compensation_label}` : ""}
                            </p>
                          </div>
                          <Badge variant={OPP_STATUS_BADGE[opp.opportunity_status]}>
                            {opp.opportunity_status}
                          </Badge>
                        </div>

                        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                          <Badge variant="outline" className="capitalize">
                            {opp.opportunity_type.replace(/_/g, " ")} · {opp.remote_type}
                          </Badge>
                          <span>
                            {opp.views_count} views • {opp.external_apply_clicks} clicks •{" "}
                            {opp.applications_count} apps
                          </span>
                          {opp.deadline_at ? (
                            <span>Due {new Date(opp.deadline_at).toLocaleDateString()}</span>
                          ) : null}
                        </div>

                        <div className="flex flex-wrap gap-1.5 pt-1">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setManagingOpp(opp)}
                          >
                            <Users className="h-3.5 w-3.5" aria-hidden="true" />
                            Applicants ({opp.applications_count})
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={downloadingOppId === opp.id}
                            onClick={() => void handleDownloadExcel(opp)}
                          >
                            <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                            {downloadingOppId === opp.id ? "Exporting..." : "Excel"}
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={!isApproved}
                            onClick={() => openEditModal(opp)}
                          >
                            Edit
                          </Button>
                          {opp.opportunity_status === "draft" ||
                          opp.opportunity_status === "closed" ? (
                            <Button
                              size="sm"
                              variant="accent"
                              disabled={!isApproved || publishMutation.isPending}
                              onClick={() => publishMutation.mutate(opp.id)}
                            >
                              Publish
                            </Button>
                          ) : null}
                          {opp.opportunity_status === "published" ? (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={!isApproved || closeMutation.isPending}
                              onClick={() => closeMutation.mutate(opp.id)}
                            >
                              <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                              Close
                            </Button>
                          ) : null}
                          {opp.apply_url ? (
                            <Button
                              size="sm"
                              variant="ghost"
                              asChild
                              aria-label={`Open apply URL for ${opp.title}`}
                            >
                              <a href={opp.apply_url} target="_blank" rel="noopener noreferrer">
                                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                              </a>
                            </Button>
                          ) : null}
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={!isApproved || deleteMutation.isPending}
                            onClick={() => setDeleteTarget(opp)}
                            aria-label={`Delete ${opp.title}`}
                          >
                            <Trash2 className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="hidden md:block">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Role &amp; Company</TableHead>
                          <TableHead>Type &amp; Mode</TableHead>
                          <TableHead>Status</TableHead>
                          <TableHead>Engagement</TableHead>
                          <TableHead>Deadline</TableHead>
                          <TableHead className="text-right">Workflow</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {opportunities.map((opp) => (
                          <TableRow key={opp.id}>
                            <TableCell>
                              <p className="font-semibold text-foreground">{opp.title}</p>
                              <p className="text-xs text-muted-foreground">
                                {opp.company} • {opp.location}
                                {opp.compensation_label ? ` • ${opp.compensation_label}` : ""}
                              </p>
                            </TableCell>
                            <TableCell>
                              <p className="text-xs font-medium capitalize text-foreground">
                                {opp.opportunity_type.replace(/_/g, " ")}
                              </p>
                              <p className="text-xs capitalize text-muted-foreground">
                                {opp.remote_type}
                              </p>
                            </TableCell>
                            <TableCell>
                              <Badge variant={OPP_STATUS_BADGE[opp.opportunity_status]}>
                                {opp.opportunity_status}
                              </Badge>
                            </TableCell>
                            <TableCell className="text-xs text-muted-foreground">
                              {opp.views_count} views • {opp.external_apply_clicks} clicks •{" "}
                              {opp.applications_count} apps
                            </TableCell>
                            <TableCell className="text-xs text-muted-foreground">
                              {opp.deadline_at ? new Date(opp.deadline_at).toLocaleDateString() : "—"}
                            </TableCell>
                            <TableCell className="text-right">
                              <div className="inline-flex flex-wrap justify-end gap-1.5">
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => setManagingOpp(opp)}
                                >
                                  <Users className="h-3.5 w-3.5" aria-hidden="true" />
                                  Applicants ({opp.applications_count})
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={downloadingOppId === opp.id}
                                  onClick={() => void handleDownloadExcel(opp)}
                                  title="Download applied students Excel (.xlsx) sheet"
                                >
                                  <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                                  {downloadingOppId === opp.id ? "Exporting..." : "Excel"}
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={!isApproved}
                                  onClick={() => openEditModal(opp)}
                                >
                                  Edit
                                </Button>
                                {opp.opportunity_status === "draft" ||
                                opp.opportunity_status === "closed" ? (
                                  <Button
                                    size="sm"
                                    variant="accent"
                                    disabled={!isApproved || publishMutation.isPending}
                                    onClick={() => publishMutation.mutate(opp.id)}
                                  >
                                    Publish
                                  </Button>
                                ) : null}
                                {opp.opportunity_status === "published" ? (
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    disabled={!isApproved || closeMutation.isPending}
                                    onClick={() => closeMutation.mutate(opp.id)}
                                  >
                                    <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                                    Close
                                  </Button>
                                ) : null}
                                {opp.apply_url ? (
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    asChild
                                    aria-label={`Open apply URL for ${opp.title}`}
                                  >
                                    <a href={opp.apply_url} target="_blank" rel="noopener noreferrer">
                                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                                    </a>
                                  </Button>
                                ) : null}
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={!isApproved || deleteMutation.isPending}
                                  onClick={() => setDeleteTarget(opp)}
                                  aria-label={`Delete ${opp.title}`}
                                >
                                  <Trash2 className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
                                </Button>
                              </div>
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
        ) : null}

        {activeTab === "all" || activeTab === "profile" ? (
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2">
                  <Building2 className="h-5 w-5 shrink-0 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                  Institutional Placement Profile
                </CardTitle>
                <Badge variant={APPROVAL_BADGE[profile.approval_status]} className="shrink-0 capitalize">
                  {profile.approval_status}
                </Badge>
              </div>
              <CardDescription>
                Manage your officer credentials and college placement cell metadata ({profile.official_email})
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setSavedNotice(null);
                  updateProfileMutation.mutate();
                }}
                className="grid gap-4 sm:grid-cols-2"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-full-name">Full Name</Label>
                  <Input
                    id="tpo-full-name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-institution">College / Institution Name</Label>
                  <Input
                    id="tpo-institution"
                    value={institutionName}
                    onChange={(e) => setInstitutionName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-dept">Department</Label>
                  <Input
                    id="tpo-dept"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-desig">Designation</Label>
                  <Input
                    id="tpo-desig"
                    value={designation}
                    onChange={(e) => setDesignation(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="tpo-phone">Contact Number</Label>
                  <Input
                    id="tpo-phone"
                    value={contactNumber}
                    onChange={(e) => setContactNumber(e.target.value)}
                    required
                  />
                </div>

                {updateProfileMutation.isError ? (
                  <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-900 dark:border dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200 sm:col-span-2">
                    {updateProfileMutation.error instanceof ApiError
                      ? updateProfileMutation.error.message
                      : "Could not save profile changes."}
                  </p>
                ) : null}

                {savedNotice ? (
                  <p className="rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-900 dark:border dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200 sm:col-span-2">
                    {savedNotice}
                  </p>
                ) : null}

                <div className="sm:col-span-2">
                  <Button type="submit" disabled={updateProfileMutation.isPending}>
                    {updateProfileMutation.isPending ? "Saving..." : "Save Institutional Profile"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        ) : null}
      </div>

      <TpoOpportunityModal
        open={modalOpen}
        onClose={() => {
          setModalOpen(false);
          setEditingOpp(null);
        }}
        editing={editingOpp}
        submitting={saveOpportunityMutation.isPending}
        errorMessage={
          saveOpportunityMutation.isError
            ? saveOpportunityMutation.error instanceof ApiError
              ? saveOpportunityMutation.error.message
              : "Could not save opportunity. Check your fields."
            : null
        }
        onSubmit={(payload) => saveOpportunityMutation.mutate(payload)}
      />

      <TpoOpportunityManageModal
        opportunity={managingOpp}
        isApproved={Boolean(isApproved)}
        onClose={() => setManagingOpp(null)}
      />

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete Opportunity"
        description={`Are you sure you want to permanently delete "${deleteTarget?.title ?? ""}"? This cannot be undone.`}
        footer={
          <>
            <Button
              type="button"
              variant="outline"
              onClick={() => setDeleteTarget(null)}
              disabled={deleteMutation.isPending}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="accent"
              className="bg-red-600 hover:bg-red-700"
              disabled={deleteMutation.isPending || !deleteTarget}
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
            >
              {deleteMutation.isPending ? "Deleting..." : "Confirm Delete"}
            </Button>
          </>
        }
      >
        <p className="text-sm text-muted-foreground">
          Published opportunities can alternatively be closed so existing analytics remain visible in
          your placement reports.
        </p>
      </Modal>
    </AppShell>
  );
}
