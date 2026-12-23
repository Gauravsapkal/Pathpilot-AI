import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Building2,
  CalendarClock,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  MapPin,
  Radio,
  Trash2,
} from "lucide-react";
import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { resolveWorkspaceMode } from "@/lib/workspace";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { NotificationPreferencesCard } from "@/components/shared/NotificationPreferencesCard";
import { SearchBar } from "@/components/shared/SearchBar";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { DEMO_JOBS, type DemoJob } from "@/data/demoData";
import { ApiError, apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useRealtime } from "@/lib/realtime";

type ApplicationStatus =
  | "saved"
  | "applied"
  | "interviewing"
  | "offer"
  | "rejected"
  | "withdrawn";

type CampusApplicationStatus =
  | "applied"
  | "shortlisted"
  | "round_1"
  | "round_2"
  | "hr"
  | "offered"
  | "rejected"
  | "withdrawn";

interface PublicPlacementRound {
  id: string;
  round_number: number;
  round_type: string;
  title: string;
  description: string | null;
  scheduled_at: string | null;
  venue: string | null;
  meeting_link: string | null;
  instructions: string | null;
  is_completed: boolean;
}

interface CampusApplicationItem {
  id: string;
  job_id: string;
  job_title: string;
  company: string;
  location: string;
  institution_name: string;
  opportunity_type: string;
  status: CampusApplicationStatus;
  cover_note: string | null;
  tpo_notes: string | null;
  applied_at: string;
  updated_at: string;
}

interface JobSourceStatus {
  provider_key: string;
  display_name: string;
  is_enabled: boolean;
  health_status: string;
  last_sync_at: string | null;
  attribution_text: string;
}

interface JobSummary {
  id: string;
  source_provider: string;
  source_name: string;
  attribution_text: string;
  title: string;
  company: string;
  location: string;
  country: string | null;
  remote_type: string;
  employment_type: string;
  experience_level: string;
  required_skills: string[];
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  compensation_label?: string | null;
  posted_at: string | null;
  deadline_at?: string | null;
  last_verified_at: string;
  apply_url: string;
  accept_portal_applications?: boolean;
  is_tpo_posted?: boolean;
  posted_by_institution?: string | null;
  opportunity_type?: string | null;
  eligibility_criteria?: Record<string, unknown>;
  is_eligible?: boolean | null;
  eligibility_reasons?: string[];
  match_score: number;
  matched_skills: string[];
  is_saved: boolean;
  application_status: ApplicationStatus | null;
  campus_application_status?: CampusApplicationStatus | null;
  campus_application_id?: string | null;
  external_clicked_at?: string | null;
}

interface JobDetail extends JobSummary {
  description_sanitized: string;
  responsibilities?: string | null;
  preferred_skills?: string[];
  company_logo_url?: string | null;
  contact_info?: string | null;
  additional_instructions?: string | null;
  expires_at: string | null;
  match_breakdown: {
    match_score: number;
    matched_skills: string[];
    missing_skills: string[];
    match_reasons: string[];
    methodology_note: string;
  };
  placement_rounds?: PublicPlacementRound[];
}

interface JobSearchPage {
  items: JobSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  sources: JobSourceStatus[];
}

interface JobApplicationItem {
  id: string;
  job_id: string;
  job_title: string;
  company: string;
  location: string;
  remote_type: string;
  apply_url: string;
  source_name: string;
  attribution_text: string;
  status: ApplicationStatus;
  applied_at: string | null;
  notes: string | null;
  tracker_notice: string;
  updated_at: string;
}

interface JobAlertItem {
  id: string;
  keywords: string;
  location: string | null;
  remote_type: string | null;
  frequency: "instant" | "daily" | "weekly";
  is_active: boolean;
  created_at: string;
}

const APP_STATUS_OPTIONS: Array<{ value: ApplicationStatus; label: string }> = [
  { value: "saved", label: "Saved" },
  { value: "applied", label: "Applied" },
  { value: "interviewing", label: "Interviewing" },
  { value: "offer", label: "Offer" },
  { value: "rejected", label: "Rejected" },
  { value: "withdrawn", label: "Withdrawn" },
];

function formatCompensation(
  min: number | null,
  max: number | null,
  currency: string | null
): string {
  if (min == null && max == null) return "Compensation not disclosed";
  const cur = currency ?? "";
  if (min != null && max != null && min !== max) {
    return `${cur} ${min.toLocaleString()} – ${max.toLocaleString()}`.trim();
  }
  const single = max ?? min ?? 0;
  return `${cur} ${single.toLocaleString()}`.trim();
}

function PublicJobsPreviewShell() {
  const { user } = useAuth();
  const [query, setQuery] = React.useState("");
  const [workMode, setWorkMode] = React.useState("all");
  const [savedIds, setSavedIds] = React.useState<string[]>(["demo-job-1"]);
  const [selectedJob, setSelectedJob] = React.useState<DemoJob | null>(null);

  const toggleSave = (id: string) => {
    setSavedIds((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  const filtered = DEMO_JOBS.filter((job) => {
    const matchesMode =
      workMode === "all" ||
      (workMode === "saved" ? savedIds.includes(job.id) : job.remoteType === workMode);
    const q = query.trim().toLowerCase();
    const matchesText =
      !q ||
      job.title.toLowerCase().includes(q) ||
      job.company.toLowerCase().includes(q) ||
      job.location.toLowerCase().includes(q) ||
      job.skills.some((s) => s.toLowerCase().includes(q));
    return matchesMode && matchesText;
  });

  return (
    <AppShell title="Job Discovery" mode={resolveWorkspaceMode(user?.role)}>
      <DemoBanner
        title="Sample Preview Mode — Sign In for Live Synced Jobs"
        description="Unauthenticated visitors see clearly marked sample cards. Sign in with a verified student account to search PostgreSQL-cached real jobs (Himalayas, Greenhouse, Lever, Adzuna), view skill match scores, save jobs, and track applications."
      />
      <div className="flex justify-end">
        <Link to="/login">
          <Button size="sm" variant="accent">
            Sign In to Discover Real Jobs
          </Button>
        </Link>
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs
          value={workMode}
          onValueChange={setWorkMode}
          items={[
            { id: "all", label: "All Samples", count: DEMO_JOBS.length },
            { id: "remote", label: "Remote" },
            { id: "hybrid", label: "Hybrid" },
            { id: "onsite", label: "Onsite" },
            { id: "saved", label: "Saved", count: savedIds.length },
          ]}
        />

        <SearchBar
          value={query}
          onChange={setQuery}
          placeholder="Search role, location, or skill..."
          ariaLabel="Search sample jobs"
          className="lg:max-w-xs"
        />
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" aria-hidden="true" />}
          title="No sample listings match those filters"
          description="Adjust your work mode filter or search keyword to view available job shell cards."
          actionLabel="Show All Sample Jobs"
          onAction={() => {
            setQuery("");
            setWorkMode("all");
          }}
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((job) => {
            const isSaved = savedIds.includes(job.id);
            return (
              <Card key={job.id} className="hover:border-indigo-200">
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="demo">Demo Listing</Badge>
                      <Badge variant="default">{job.remoteType.toUpperCase()}</Badge>
                      <Badge variant="secondary">{job.experienceLevel}</Badge>
                      <span className="text-xs text-muted-foreground">{job.postedLabel}</span>
                    </div>
                    <CardTitle className="text-lg">{job.title}</CardTitle>
                    <CardDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="font-medium text-foreground">{job.company}</span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                        {job.location}
                      </span>
                      <span>{job.compensation}</span>
                    </CardDescription>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="success">{job.matchPreview}% Preview Match</Badge>
                    <Button
                      type="button"
                      variant={isSaved ? "secondary" : "outline"}
                      size="sm"
                      onClick={() => toggleSave(job.id)}
                    >
                      {isSaved ? (
                        <>
                          <BookmarkCheck className="h-4 w-4 text-indigo-700" aria-hidden="true" />
                          Saved
                        </>
                      ) : (
                        <>
                          <Bookmark className="h-4 w-4" aria-hidden="true" />
                          Save
                        </>
                      )}
                    </Button>
                    <Button type="button" size="sm" onClick={() => setSelectedJob(job)}>
                      Inspect Role
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="flex flex-wrap items-center justify-between gap-2 pt-0">
                  <div className="flex flex-wrap gap-1.5">
                    {job.skills.map((skill) => (
                      <Badge key={skill} variant="outline">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                  <span className="text-xs text-muted-foreground">
                    Source: {job.sourceAttribution}
                  </span>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={Boolean(selectedJob)}
        onClose={() => setSelectedJob(null)}
        title={selectedJob?.title ?? "Job Details"}
        description={
          selectedJob
            ? `${selectedJob.company} · ${selectedJob.location} · Sample Phase 2 Preview`
            : undefined
        }
      >
        {selectedJob ? (
          <div className="space-y-4">
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-200">
              Sign in with a verified student account to inspect real synced postings, save jobs to
              PostgreSQL, and track your application status.
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setSelectedJob(null)}>
                Close
              </Button>
              <Link to="/login">
                <Button variant="accent">Sign In</Button>
              </Link>
            </div>
          </div>
        ) : null}
      </Modal>
    </AppShell>
  );
}

function LiveJobsWorkspace() {
  const { user } = useAuth();
  const isStudent = user?.role === "student";
  const isTpo = user?.role === "tpo";
  const mode = resolveWorkspaceMode(user?.role);
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { connected } = useRealtime();

  const initialTab = searchParams.get("tab") ?? "discover";
  const initialScope = searchParams.get("scope") === "tpo" ? "tpo" : "all";
  const [activeTab, setActiveTab] = React.useState(initialTab);
  const [query, setQuery] = React.useState("");
  const [locationFilter, setLocationFilter] = React.useState("");
  const [remoteType, setRemoteType] = React.useState("");
  const [employmentType, setEmploymentType] = React.useState("");
  const [experienceLevel, setExperienceLevel] = React.useState("");
  const [sourceScope, setSourceScope] = React.useState<"all" | "tpo" | "external">(initialScope);
  const [opportunityType, setOpportunityType] = React.useState("");
  const [skillsFilter, setSkillsFilter] = React.useState("");
  const [salaryMinFilter, setSalaryMinFilter] = React.useState("");
  const [eligibleOnly, setEligibleOnly] = React.useState(false);
  const [sortBy, setSortBy] = React.useState<"match" | "recent" | "deadline" | "salary">("match");
  const [page, setPage] = React.useState(1);

  const [selectedJobId, setSelectedJobId] = React.useState<string | null>(null);
  const [trackerStatus, setTrackerStatus] = React.useState<ApplicationStatus>("applied");
  const [trackerNotes, setTrackerNotes] = React.useState("");
  const [campusCoverNote, setCampusCoverNote] = React.useState("");
  const [campusContactPhone, setCampusContactPhone] = React.useState("");

  const [alertKeywords, setAlertKeywords] = React.useState("");
  const [alertLocation, setAlertLocation] = React.useState("");
  const [alertRemoteType, setAlertRemoteType] = React.useState("");
  const [alertFrequency, setAlertFrequency] = React.useState<"instant" | "daily" | "weekly">(
    "daily"
  );

  React.useEffect(() => {
    const tabParam = searchParams.get("tab");
    if (tabParam && ["discover", "saved", "applications", "alerts"].includes(tabParam)) {
      setActiveTab(tabParam);
    }
  }, [searchParams]);

  const handleTabChange = (nextTab: string) => {
    setActiveTab(nextTab);
    setSearchParams(nextTab === "discover" ? {} : { tab: nextTab });
  };

  const jobsQuery = useQuery({
    queryKey: [
      "jobs-search",
      query,
      locationFilter,
      remoteType,
      employmentType,
      experienceLevel,
      sourceScope,
      opportunityType,
      skillsFilter,
      salaryMinFilter,
      eligibleOnly,
      sortBy,
      page,
    ],
    queryFn: () => {
      const params = new URLSearchParams();
      if (query.trim()) params.set("q", query.trim());
      if (locationFilter.trim()) params.set("location", locationFilter.trim());
      if (remoteType) params.set("remote_type", remoteType);
      if (employmentType) params.set("employment_type", employmentType);
      if (experienceLevel) params.set("experience_level", experienceLevel);
      if (sourceScope !== "all") params.set("source_scope", sourceScope);
      if (opportunityType) params.set("opportunity_type", opportunityType);
      if (skillsFilter.trim()) params.set("skills", skillsFilter.trim());
      if (salaryMinFilter.trim() && Number(salaryMinFilter) > 0) {
        params.set("salary_min", salaryMinFilter.trim());
      }
      if (eligibleOnly) params.set("eligible_only", "true");
      params.set("sort", sortBy);
      params.set("page", String(page));
      params.set("page_size", "12");
      return apiRequest<JobSearchPage>(`/jobs?${params.toString()}`);
    },
  });

  const savedQuery = useQuery({
    queryKey: ["jobs-saved"],
    queryFn: () => apiRequest<JobSummary[]>("/jobs/saved"),
    enabled: isStudent,
  });

  const applicationsQuery = useQuery({
    queryKey: ["applications-me"],
    queryFn: () => apiRequest<JobApplicationItem[]>("/applications/me"),
    enabled: isStudent,
  });

  const campusAppsQuery = useQuery({
    queryKey: ["campus-applications-me"],
    queryFn: () => apiRequest<CampusApplicationItem[]>("/campus-applications/me"),
    enabled: isStudent,
  });

  const alertsQuery = useQuery({
    queryKey: ["job-alerts"],
    queryFn: () => apiRequest<JobAlertItem[]>("/job-alerts"),
    enabled: isStudent,
  });

  const detailQuery = useQuery({
    queryKey: ["job-detail", selectedJobId],
    queryFn: () => apiRequest<JobDetail>(`/jobs/${selectedJobId}`),
    enabled: Boolean(selectedJobId),
  });

  React.useEffect(() => {
    if (detailQuery.data?.data) {
      setTrackerStatus(detailQuery.data.data.application_status ?? "applied");
    }
  }, [detailQuery.data]);

  const toggleSaveMutation = useMutation({
    mutationFn: ({ jobId, isSaved }: { jobId: string; isSaved: boolean }) =>
      apiRequest<{ job_id: string; is_saved: boolean }>(`/jobs/${jobId}/save`, {
        method: isSaved ? "DELETE" : "POST",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-saved"] });
      if (selectedJobId) {
        void queryClient.invalidateQueries({ queryKey: ["job-detail", selectedJobId] });
      }
    },
  });

  const externalClickMutation = useMutation({
    mutationFn: (jobId: string) =>
      apiRequest<{ job_id: string; clicked_at: string; external_apply_clicks: number }>(
        `/jobs/${jobId}/external-click`,
        { method: "POST" }
      ),
    onSuccess: (_data, jobId) => {
      void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-saved"] });
      if (selectedJobId === jobId) {
        void queryClient.invalidateQueries({ queryKey: ["job-detail", jobId] });
      }
    },
  });

  const upsertAppMutation = useMutation({
    mutationFn: (payload: { job_id: string; status: ApplicationStatus; notes?: string }) =>
      apiRequest<JobApplicationItem>("/applications", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["applications-me"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-saved"] });
      if (selectedJobId) {
        void queryClient.invalidateQueries({ queryKey: ["job-detail", selectedJobId] });
      }
    },
  });

  const updateAppMutation = useMutation({
    mutationFn: ({
      applicationId,
      status,
      notes,
    }: {
      applicationId: string;
      status?: ApplicationStatus;
      notes?: string;
    }) =>
      apiRequest<JobApplicationItem>(`/applications/${applicationId}`, {
        method: "PATCH",
        body: JSON.stringify({ status, notes }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["applications-me"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
    },
  });

  const createAlertMutation = useMutation({
    mutationFn: () =>
      apiRequest<JobAlertItem>("/job-alerts", {
        method: "POST",
        body: JSON.stringify({
          keywords: alertKeywords.trim(),
          location: alertLocation.trim() || null,
          remote_type: alertRemoteType || null,
          frequency: alertFrequency,
        }),
      }),
    onSuccess: () => {
      setAlertKeywords("");
      setAlertLocation("");
      void queryClient.invalidateQueries({ queryKey: ["job-alerts"] });
    },
  });

  const toggleAlertMutation = useMutation({
    mutationFn: ({ alertId, isActive }: { alertId: string; isActive: boolean }) =>
      apiRequest<JobAlertItem>(`/job-alerts/${alertId}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: isActive }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["job-alerts"] });
    },
  });

  const deleteAlertMutation = useMutation({
    mutationFn: (alertId: string) =>
      apiRequest<void>(`/job-alerts/${alertId}`, { method: "DELETE" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["job-alerts"] });
    },
  });

  const campusApplyMutation = useMutation({
    mutationFn: ({
      jobId,
      coverNote,
      contactPhone,
    }: {
      jobId: string;
      coverNote?: string;
      contactPhone?: string;
    }) =>
      apiRequest<CampusApplicationItem>(`/jobs/${jobId}/campus-apply`, {
        method: "POST",
        body: JSON.stringify({
          cover_note: coverNote?.trim() || null,
          contact_phone: contactPhone?.trim() || null,
        }),
      }),
    onSuccess: (_res, vars) => {
      setCampusCoverNote("");
      void queryClient.invalidateQueries({ queryKey: ["campus-applications-me"] });
      void queryClient.invalidateQueries({ queryKey: ["student-profile-me"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-saved"] });
      void queryClient.invalidateQueries({ queryKey: ["job-detail", vars.jobId] });
    },
  });

  const campusWithdrawMutation = useMutation({
    mutationFn: (jobId: string) =>
      apiRequest<CampusApplicationItem>(`/jobs/${jobId}/my-application`, {
        method: "DELETE",
      }),
    onSuccess: (_res, jobId) => {
      void queryClient.invalidateQueries({ queryKey: ["campus-applications-me"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-search"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs-saved"] });
      void queryClient.invalidateQueries({ queryKey: ["job-detail", jobId] });
    },
  });

  const searchPage = jobsQuery.data?.data;
  const savedJobs = savedQuery.data?.data ?? [];
  const applications = applicationsQuery.data?.data ?? [];
  const campusApplications = campusAppsQuery.data?.data ?? [];
  const alerts = alertsQuery.data?.data ?? [];

  const renderJobCard = (job: JobSummary) => (
    <Card key={job.id} className="hover:border-indigo-200">
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            {job.is_tpo_posted ? (
              <Badge variant="purple" className="gap-1">
                <Building2 className="h-3 w-3" aria-hidden="true" />
                Posted by TPO
              </Badge>
            ) : (
              <Badge variant="purple">{job.source_name}</Badge>
            )}
            <Badge variant="default">{job.remote_type.toUpperCase()}</Badge>
            <Badge variant="secondary" className="capitalize">
              {(job.opportunity_type || job.employment_type).replace(/_/g, " ")} ·{" "}
              {job.experience_level}
            </Badge>
            {job.is_eligible === true ? (
              <Badge variant="success">Eligible</Badge>
            ) : job.is_eligible === false ? (
              <Badge variant="warning">Check Eligibility</Badge>
            ) : null}
            {job.campus_application_status ? (
              <Badge variant="success" className="capitalize">
                Campus: {job.campus_application_status.replace(/_/g, " ")}
              </Badge>
            ) : job.application_status ? (
              <Badge variant="success" className="capitalize">
                Status: {job.application_status}
              </Badge>
            ) : job.external_clicked_at ? (
              <Badge variant="outline">External Link Visited</Badge>
            ) : null}
          </div>
          <CardTitle className="text-lg">{job.title}</CardTitle>
          <CardDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="font-medium text-foreground">{job.company}</span>
            {job.is_tpo_posted && job.posted_by_institution ? (
              <span className="inline-flex items-center gap-1 font-medium text-indigo-700 dark:text-cyan-300">
                <Building2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                {job.posted_by_institution}
              </span>
            ) : null}
            <span className="inline-flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {job.location}
            </span>
            <span>
              {job.compensation_label ||
                formatCompensation(job.salary_min, job.salary_max, job.salary_currency)}
            </span>
            {job.deadline_at ? (
              <span className="inline-flex items-center gap-1 text-amber-700 dark:text-amber-300">
                <CalendarClock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                Deadline {new Date(job.deadline_at).toLocaleDateString()}
              </span>
            ) : null}
          </CardDescription>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isStudent ? (
            <Badge variant={job.match_score >= 70 ? "success" : "default"}>
              {job.match_score}% Match
            </Badge>
          ) : null}
          {isStudent ? (
            <Button
              type="button"
              variant={job.is_saved ? "secondary" : "outline"}
              size="sm"
              disabled={toggleSaveMutation.isPending}
              onClick={() => toggleSaveMutation.mutate({ jobId: job.id, isSaved: job.is_saved })}
            >
              {job.is_saved ? (
                <>
                  <BookmarkCheck className="h-4 w-4 text-indigo-700 dark:text-cyan-300" aria-hidden="true" />
                  Saved
                </>
              ) : (
                <>
                  <Bookmark className="h-4 w-4" aria-hidden="true" />
                  Save
                </>
              )}
            </Button>
          ) : null}
          <Button type="button" size="sm" onClick={() => setSelectedJobId(job.id)}>
            {!isStudent
              ? "View Details"
              : job.accept_portal_applications && !job.campus_application_status
                ? "Inspect & Apply"
                : "Inspect & Track"}
          </Button>
          {job.apply_url ? (
            <a
              href={job.apply_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => {
                if (isStudent) externalClickMutation.mutate(job.id);
              }}
              className="inline-flex h-8 items-center gap-1 rounded-lg bg-indigo-600 px-3 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              {isStudent ? "Apply Now" : "External Link"}
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          ) : null}
        </div>
      </CardHeader>

      <CardContent className="flex flex-wrap items-center justify-between gap-2 pt-0">
        <div className="flex flex-wrap gap-1.5">
          {job.required_skills.length > 0 ? (
            job.required_skills.map((skill) => (
              <Badge
                key={skill}
                variant={(job.matched_skills ?? []).includes(skill) ? "success" : "outline"}
              >
                {skill}
              </Badge>
            ))
          ) : (
            <span className="text-xs text-muted-foreground">General skill requirements</span>
          )}
        </div>
        <span className="text-xs text-muted-foreground">
          {job.attribution_text} · Verified{" "}
          {new Date(job.last_verified_at).toLocaleDateString()}
        </span>
      </CardContent>
    </Card>
  );

  return (
    <AppShell
      title={isTpo ? "Published Student Job Board" : "Job Discovery & Applications"}
      mode={mode}
    >
      <div className="glass-surface flex flex-col gap-3 rounded-2xl border border-blue-200/70 bg-blue-50/55 p-4 dark:border-cyan-400/20 dark:bg-blue-500/10 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm font-semibold text-foreground">
            {isTpo
              ? "TPO Student-View Preview — Live Campus & External Feed"
              : "Cached Provider Feed (Zero Request-Time Scraping)"}
          </p>
          <p className="text-xs text-muted-foreground">
            {searchPage?.sources
              .filter((s) => s.is_enabled)
              .map((s) => `${s.display_name} (${s.health_status})`)
              .join(" · ") || "PostgreSQL job index"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={connected ? "success" : "secondary"} className="gap-1">
            <Radio className="h-3 w-3" aria-hidden="true" />
            {connected ? "WebSocket Live" : "Connecting Live Updates"}
          </Badge>
          {isTpo ? (
            <Button asChild size="sm" variant="accent">
              <Link to="/tpo?tab=opportunities">Manage Campus Drives</Link>
            </Button>
          ) : null}
        </div>
      </div>

      {isStudent ? (
        <Tabs
          value={activeTab}
          onValueChange={handleTabChange}
          items={[
            { id: "discover", label: "Discover Jobs", count: searchPage?.total ?? 0 },
            { id: "saved", label: "Saved Jobs", count: savedJobs.length },
            {
              id: "applications",
              label: "Applications",
              count: applications.length + campusApplications.length,
            },
            { id: "alerts", label: "Job Alerts", count: alerts.length },
          ]}
        />
      ) : null}

      {activeTab === "discover" ? (
        <div className="space-y-4">
          <Card>
            <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-6">
              <div className="lg:col-span-2">
                <Label htmlFor="job-search-q" className="sr-only">
                  Search jobs
                </Label>
                <SearchBar
                  value={query}
                  onChange={(val) => {
                    setQuery(val);
                    setPage(1);
                  }}
                  placeholder="Search role, company, or skill..."
                  ariaLabel="Search live jobs"
                />
              </div>

              <div>
                <Label htmlFor="job-location" className="sr-only">
                  Location
                </Label>
                <Input
                  id="job-location"
                  value={locationFilter}
                  onChange={(e) => {
                    setLocationFilter(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Location (e.g. India, Remote)"
                />
              </div>

              <div>
                <Label htmlFor="job-remote" className="sr-only">
                  Work mode
                </Label>
                <Select
                  id="job-remote"
                  aria-label="Filter by work mode"
                  value={remoteType}
                  onChange={(e) => {
                    setRemoteType(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">All Work Modes</option>
                  <option value="remote">Remote</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">Onsite</option>
                </Select>
              </div>

              <div>
                <Label htmlFor="job-emp" className="sr-only">
                  Employment type
                </Label>
                <Select
                  id="job-emp"
                  aria-label="Filter by employment type"
                  value={employmentType}
                  onChange={(e) => {
                    setEmploymentType(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">All Role Types</option>
                  <option value="internship">Internship</option>
                  <option value="full_time">Full Time</option>
                  <option value="contract">Contract</option>
                </Select>
              </div>

              <div className="flex gap-2">
                <Select
                  aria-label="Filter by experience level"
                  value={experienceLevel}
                  onChange={(e) => {
                    setExperienceLevel(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">All Levels</option>
                  <option value="internship">Internship</option>
                  <option value="fresher">Fresher</option>
                  <option value="entry">Entry</option>
                  <option value="mid">Mid</option>
                  <option value="senior">Senior</option>
                </Select>
                <Select
                  aria-label="Sort jobs"
                  value={sortBy}
                  onChange={(e) =>
                    setSortBy(e.target.value as "match" | "recent" | "deadline" | "salary")
                  }
                >
                  <option value="match">Best Match</option>
                  <option value="recent">Newest First</option>
                  <option value="deadline">Deadline Soonest</option>
                  <option value="salary">Salary</option>
                </Select>
              </div>

              <div>
                <Label htmlFor="job-source-scope" className="sr-only">
                  Source Scope
                </Label>
                <Select
                  id="job-source-scope"
                  aria-label="Filter by opportunity source"
                  value={sourceScope}
                  onChange={(e) => {
                    setSourceScope(e.target.value as "all" | "tpo" | "external");
                    setPage(1);
                  }}
                >
                  <option value="all">All Sources (TPO + External)</option>
                  <option value="tpo">Posted by TPO Only</option>
                  <option value="external">External Job Feeds Only</option>
                </Select>
              </div>

              <div>
                <Label htmlFor="job-opp-type" className="sr-only">
                  Campus Opportunity Type
                </Label>
                <Select
                  id="job-opp-type"
                  aria-label="Filter by campus opportunity type"
                  value={opportunityType}
                  onChange={(e) => {
                    setOpportunityType(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">All Opportunity Categories</option>
                  <option value="full_time">Full-time Job</option>
                  <option value="internship">Internship</option>
                  <option value="part_time">Part-time Job</option>
                  <option value="apprenticeship">Apprenticeship</option>
                  <option value="graduate_trainee">Graduate Trainee</option>
                  <option value="placement_drive">Placement Drive</option>
                </Select>
              </div>

              <div>
                <Label htmlFor="job-skills-filter" className="sr-only">
                  Filter by skills
                </Label>
                <Input
                  id="job-skills-filter"
                  placeholder="Skills (e.g., Python, React)"
                  value={skillsFilter}
                  onChange={(e) => {
                    setSkillsFilter(e.target.value);
                    setPage(1);
                  }}
                />
              </div>

              <div>
                <Label htmlFor="job-salary-min" className="sr-only">
                  Minimum salary or stipend
                </Label>
                <Input
                  id="job-salary-min"
                  type="number"
                  min="0"
                  placeholder="Min Salary / Stipend"
                  value={salaryMinFilter}
                  onChange={(e) => {
                    setSalaryMinFilter(e.target.value);
                    setPage(1);
                  }}
                />
              </div>

              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-input bg-card px-3 py-2 text-xs font-medium text-foreground lg:col-span-2">
                <Checkbox
                  checked={eligibleOnly}
                  onChange={(e) => {
                    setEligibleOnly(e.target.checked);
                    setPage(1);
                  }}
                />
                <span>Eligible for my profile only</span>
              </label>
            </CardContent>
          </Card>

          {jobsQuery.isPending ? (
            <LoadingState rows={4} />
          ) : jobsQuery.isError ? (
            <ErrorState
              description={
                jobsQuery.error instanceof ApiError
                  ? jobsQuery.error.message
                  : "Could not load synchronized job listings."
              }
              onRetry={() => void jobsQuery.refetch()}
            />
          ) : !searchPage || searchPage.items.length === 0 ? (
            <EmptyState
              icon={<Briefcase className="h-6 w-6" aria-hidden="true" />}
              title="No matching synchronized jobs found"
              description="Try clearing your search filters or wait for the next scheduled provider sync."
              actionLabel="Reset Filters"
              onAction={() => {
                setQuery("");
                setLocationFilter("");
                setRemoteType("");
                setEmploymentType("");
                setExperienceLevel("");
                setSourceScope("all");
                setOpportunityType("");
                setSkillsFilter("");
                setSalaryMinFilter("");
                setEligibleOnly(false);
                setPage(1);
              }}
            />
          ) : (
            <div className="space-y-4">
              {searchPage.items.map(renderJobCard)}

              {searchPage.total_pages > 1 ? (
                <div className="flex items-center justify-between pt-2">
                  <span className="text-xs text-muted-foreground">
                    Page {searchPage.page} of {searchPage.total_pages} ({searchPage.total} jobs)
                  </span>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={page >= searchPage.total_pages}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              ) : null}
            </div>
          )}
        </div>
      ) : null}

      {activeTab === "saved" ? (
        savedQuery.isPending ? (
          <LoadingState rows={3} />
        ) : savedJobs.length === 0 ? (
          <EmptyState
            icon={<Bookmark className="h-6 w-6" aria-hidden="true" />}
            title="No saved jobs yet"
            description="Bookmark interesting roles from Discover Jobs to keep them handy here."
            actionLabel="Browse Jobs"
            onAction={() => handleTabChange("discover")}
          />
        ) : (
          <div className="space-y-4">{savedJobs.map(renderJobCard)}</div>
        )
      ) : null}

      {activeTab === "applications" ? (
        <div className="space-y-6">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-display text-base font-bold text-foreground">
                Campus Placement Applications ({campusApplications.length})
              </h3>
              <Badge variant="purple">Formal In-Portal Submissions</Badge>
            </div>
            {campusAppsQuery.isPending ? (
              <LoadingState rows={2} />
            ) : campusApplications.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-4 text-xs text-muted-foreground">
                No direct campus applications submitted yet. Filter by &ldquo;Posted by TPO Only&rdquo;
                to find drives accepting PathPilot Profile applications.
              </div>
            ) : (
              campusApplications.map((capp) => (
                <Card key={capp.id}>
                  <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="purple">Posted by TPO</Badge>
                        <Badge variant="success" className="capitalize">
                          Stage: {capp.status.replace(/_/g, " ")}
                        </Badge>
                      </div>
                      <CardTitle className="mt-1.5 text-base">{capp.job_title}</CardTitle>
                      <CardDescription>
                        {capp.company} · {capp.institution_name} · Applied{" "}
                        {new Date(capp.applied_at).toLocaleDateString()}
                      </CardDescription>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        onClick={() => setSelectedJobId(capp.job_id)}
                      >
                        View Rounds &amp; Details
                      </Button>
                      {capp.status !== "withdrawn" &&
                      capp.status !== "rejected" &&
                      capp.status !== "offered" ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={campusWithdrawMutation.isPending}
                          onClick={() => campusWithdrawMutation.mutate(capp.job_id)}
                        >
                          Withdraw
                        </Button>
                      ) : null}
                    </div>
                  </CardHeader>
                  {capp.tpo_notes ? (
                    <CardContent className="pt-0 text-xs text-muted-foreground">
                      <strong>TPO Note:</strong> {capp.tpo_notes}
                    </CardContent>
                  ) : null}
                </Card>
              ))
            )}
          </div>

          <div className="space-y-4">
            <h3 className="font-display text-base font-bold text-foreground">
              Self-Reported External Applications ({applications.length})
            </h3>
            <div className="rounded-xl border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground">
              <strong>Self-Reported Application Tracker:</strong> Track your progress manually after
              applying via external employer or provider links. PathPilot AI does not automatically
              submit or verify third-party applications.
            </div>

            {applicationsQuery.isPending ? (
              <LoadingState rows={3} />
            ) : applications.length === 0 ? (
              <EmptyState
                icon={<ClipboardCheck className="h-6 w-6" aria-hidden="true" />}
                title="No tracked external applications yet"
                description="Open any external job card and choose Inspect & Track to log your application status and interview notes."
                actionLabel="Discover Jobs"
                onAction={() => handleTabChange("discover")}
              />
            ) : (
              applications.map((app) => (
                <Card key={app.id}>
                  <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <CardTitle className="text-base">{app.job_title}</CardTitle>
                      <CardDescription>
                        {app.company} · {app.location} · {app.source_name}
                      </CardDescription>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <Select
                        aria-label={`Application status for ${app.job_title}`}
                        value={app.status}
                        disabled={updateAppMutation.isPending}
                        onChange={(e) =>
                          updateAppMutation.mutate({
                            applicationId: app.id,
                            status: e.target.value as ApplicationStatus,
                          })
                        }
                        className="w-40"
                      >
                        {APP_STATUS_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </Select>
                      {app.apply_url ? (
                        <a
                          href={app.apply_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex h-9 items-center gap-1 rounded-lg border border-border px-3 text-xs font-medium hover:bg-muted"
                        >
                          External Posting
                          <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                        </a>
                      ) : null}
                    </div>
                  </CardHeader>
                  {app.notes ? (
                    <CardContent className="pt-0 text-sm text-muted-foreground">
                      <strong>Notes:</strong> {app.notes}
                    </CardContent>
                  ) : null}
                </Card>
              ))
            )}
          </div>
        </div>
      ) : null}

      {activeTab === "alerts" ? (
        <div className="space-y-4">
          <NotificationPreferencesCard />

          <Card>
            <CardHeader>
              <CardTitle>Create Job Search Alert</CardTitle>
              <CardDescription>
                Save keyword & location criteria to highlight new synchronized roles.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (alertKeywords.trim().length >= 2) {
                    createAlertMutation.mutate();
                  }
                }}
                className="grid gap-3 sm:grid-cols-12 sm:items-end"
              >
                <div className="space-y-1 sm:col-span-4">
                  <Label htmlFor="alert-keywords">Keywords</Label>
                  <Input
                    id="alert-keywords"
                    required
                    minLength={2}
                    placeholder="e.g. Python SQL Intern"
                    value={alertKeywords}
                    onChange={(e) => setAlertKeywords(e.target.value)}
                  />
                </div>
                <div className="space-y-1 sm:col-span-3">
                  <Label htmlFor="alert-location">Location (optional)</Label>
                  <Input
                    id="alert-location"
                    placeholder="e.g. India, Remote"
                    value={alertLocation}
                    onChange={(e) => setAlertLocation(e.target.value)}
                  />
                </div>
                <div className="space-y-1 sm:col-span-2">
                  <Label htmlFor="alert-remote">Work mode</Label>
                  <Select
                    id="alert-remote"
                    value={alertRemoteType}
                    onChange={(e) => setAlertRemoteType(e.target.value)}
                  >
                    <option value="">Any</option>
                    <option value="remote">Remote</option>
                    <option value="hybrid">Hybrid</option>
                    <option value="onsite">Onsite</option>
                  </Select>
                </div>
                <div className="space-y-1 sm:col-span-2">
                  <Label htmlFor="alert-freq">Frequency</Label>
                  <Select
                    id="alert-freq"
                    value={alertFrequency}
                    onChange={(e) =>
                      setAlertFrequency(e.target.value as "instant" | "daily" | "weekly")
                    }
                  >
                    <option value="instant">Instant</option>
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                  </Select>
                </div>
                <div className="sm:col-span-1">
                  <Button
                    type="submit"
                    variant="accent"
                    className="w-full"
                    disabled={createAlertMutation.isPending}
                  >
                    Add
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {alerts.length === 0 ? (
            <EmptyState
              icon={<Bell className="h-6 w-6" aria-hidden="true" />}
              title="No saved job alerts"
              description="Create an alert above to track keywords across incoming provider syncs."
            />
          ) : (
            <div className="space-y-3">
              {alerts.map((alert) => (
                <Card key={alert.id}>
                  <CardContent className="flex flex-col gap-3 pt-5 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="font-semibold text-foreground">{alert.keywords}</p>
                      <p className="text-xs text-muted-foreground">
                        {alert.location || "Any location"} ·{" "}
                        {alert.remote_type ? alert.remote_type.toUpperCase() : "Any work mode"} ·{" "}
                        {alert.frequency}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant={alert.is_active ? "secondary" : "outline"}
                        onClick={() =>
                          toggleAlertMutation.mutate({
                            alertId: alert.id,
                            isActive: !alert.is_active,
                          })
                        }
                      >
                        {alert.is_active ? "Active" : "Paused"}
                      </Button>
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        aria-label={`Delete alert ${alert.keywords}`}
                        onClick={() => deleteAlertMutation.mutate(alert.id)}
                      >
                        <Trash2 className="h-4 w-4 text-rose-600" aria-hidden="true" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      ) : null}

      <Modal
        open={Boolean(selectedJobId)}
        onClose={() => {
          setSelectedJobId(null);
          setTrackerNotes("");
        }}
        title={detailQuery.data?.data.title ?? "Loading Job Details..."}
        description={
          detailQuery.data?.data
            ? `${detailQuery.data.data.company} · ${detailQuery.data.data.location} · ${detailQuery.data.data.source_name}`
            : undefined
        }
      >
        {detailQuery.isPending ? (
          <LoadingState rows={3} />
        ) : detailQuery.data?.data ? (
          <div className="space-y-4">
            <div className="rounded-xl border border-indigo-200/70 bg-indigo-50/50 p-3.5 text-sm dark:border-indigo-400/25 dark:bg-indigo-500/15">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-indigo-950 dark:text-indigo-100">
                  Match Compatibility: {detailQuery.data.data.match_breakdown.match_score}%
                </span>
                <Badge variant="purple">{detailQuery.data.data.source_name}</Badge>
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-indigo-900 dark:text-indigo-200">
                {detailQuery.data.data.match_breakdown.match_reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
              {detailQuery.data.data.match_breakdown.missing_skills.length > 0 ? (
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <span className="text-xs font-medium text-muted-foreground">Missing skills:</span>
                  {detailQuery.data.data.match_breakdown.missing_skills.map((sk) => (
                    <Badge key={sk} variant="warning">
                      {sk}
                    </Badge>
                  ))}
                </div>
              ) : null}
              <p className="mt-2 text-[11px] text-muted-foreground">
                {detailQuery.data.data.match_breakdown.methodology_note}
              </p>
            </div>

            <div className="space-y-2">
              <h4 className="text-sm font-semibold text-foreground">Role Description</h4>
              <p className="whitespace-pre-line text-sm leading-relaxed text-muted-foreground">
                {detailQuery.data.data.description_sanitized ||
                  "View full role details on the employer's original posting."}
              </p>
              {detailQuery.data.data.responsibilities ? (
                <div className="pt-2">
                  <h5 className="text-xs font-semibold uppercase tracking-wide text-foreground">
                    Key Responsibilities
                  </h5>
                  <p className="mt-1 whitespace-pre-line text-sm text-muted-foreground">
                    {detailQuery.data.data.responsibilities}
                  </p>
                </div>
              ) : null}
              {detailQuery.data.data.is_tpo_posted ? (
                <div className="mt-2 rounded-xl border border-border bg-muted/30 p-3 text-xs space-y-1.5">
                  <p className="font-semibold text-foreground">
                    Posted by TPO ({detailQuery.data.data.posted_by_institution || "Campus Cell"})
                  </p>
                  {detailQuery.data.data.deadline_at ? (
                    <p className="text-amber-800 dark:text-amber-300">
                      Application Deadline:{" "}
                      {new Date(detailQuery.data.data.deadline_at).toLocaleString()}
                    </p>
                  ) : null}
                  {detailQuery.data.data.eligibility_reasons &&
                  detailQuery.data.data.eligibility_reasons.length > 0 ? (
                    <ul className="list-disc pl-4 text-muted-foreground">
                      {detailQuery.data.data.eligibility_reasons.map((er) => (
                        <li key={er}>{er}</li>
                      ))}
                    </ul>
                  ) : null}
                  {detailQuery.data.data.contact_info ? (
                    <p className="text-muted-foreground">
                      <strong>Contact:</strong> {detailQuery.data.data.contact_info}
                    </p>
                  ) : null}
                  {detailQuery.data.data.additional_instructions ? (
                    <p className="text-muted-foreground">
                      <strong>Instructions:</strong> {detailQuery.data.data.additional_instructions}
                    </p>
                  ) : null}
                </div>
              ) : null}
            </div>

            {detailQuery.data.data.is_tpo_posted &&
            detailQuery.data.data.placement_rounds &&
            detailQuery.data.data.placement_rounds.length > 0 ? (
              <div className="rounded-xl border border-border bg-muted/20 p-3.5 space-y-2.5">
                <h4 className="text-sm font-semibold text-foreground">
                  Campus Hiring Rounds &amp; Schedule
                </h4>
                <ol className="space-y-2 text-xs">
                  {detailQuery.data.data.placement_rounds.map((rnd) => (
                    <li
                      key={rnd.id}
                      className="flex flex-col gap-1 rounded-lg border border-border/70 bg-card/70 px-3 py-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-foreground">
                          Round {rnd.round_number}: {rnd.title}
                        </span>
                        <Badge variant={rnd.is_completed ? "success" : "secondary"}>
                          {rnd.is_completed ? "Completed" : rnd.round_type.replace(/_/g, " ")}
                        </Badge>
                      </div>
                      <p className="text-muted-foreground">
                        {rnd.scheduled_at
                          ? new Date(rnd.scheduled_at).toLocaleString()
                          : "Date TBA"}
                        {rnd.venue ? ` · Venue: ${rnd.venue}` : ""}
                      </p>
                      {rnd.instructions ? (
                        <p className="text-muted-foreground">{rnd.instructions}</p>
                      ) : null}
                    </li>
                  ))}
                </ol>
              </div>
            ) : null}

            {isStudent &&
            detailQuery.data.data.is_tpo_posted &&
            detailQuery.data.data.accept_portal_applications ? (
              <div className="rounded-xl border border-cyan-200 bg-cyan-50/60 p-3.5 space-y-2.5 dark:border-cyan-400/30 dark:bg-cyan-500/10">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-foreground">
                    Apply Directly with PathPilot Profile
                  </h4>
                  {detailQuery.data.data.campus_application_status ? (
                    <Badge variant="success" className="capitalize">
                      Stage: {detailQuery.data.data.campus_application_status.replace(/_/g, " ")}
                    </Badge>
                  ) : (
                    <Badge variant="purple">1-Click Campus Apply</Badge>
                  )}
                </div>

                {detailQuery.data.data.campus_application_status ? (
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <p className="text-muted-foreground">
                      Your profile snapshot has been submitted to the placement cell.
                    </p>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={campusWithdrawMutation.isPending}
                      onClick={() => campusWithdrawMutation.mutate(detailQuery.data!.data.id)}
                    >
                      {campusWithdrawMutation.isPending ? "Withdrawing..." : "Withdraw Application"}
                    </Button>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {detailQuery.data.data.is_eligible === false ? (
                      <p className="text-xs text-amber-800 dark:text-amber-300">
                        You do not currently meet all academic eligibility criteria for this drive.
                        Update your profile if your academic details changed.
                      </p>
                    ) : (
                      <>
                        <div>
                          <Label htmlFor="campus-contact-phone">
                            Mobile Number (included in TPO hiring sheet — optional if saved in profile)
                          </Label>
                          <Input
                            id="campus-contact-phone"
                            type="tel"
                            value={campusContactPhone}
                            onChange={(e) => setCampusContactPhone(e.target.value)}
                            placeholder="+91 98765 43210"
                            className="mt-1"
                          />
                        </div>
                        <div>
                          <Label htmlFor="campus-cover-note">Short Note to TPO / Recruiter (optional)</Label>
                          <Input
                            id="campus-cover-note"
                            value={campusCoverNote}
                            onChange={(e) => setCampusCoverNote(e.target.value)}
                            placeholder="Relevant project, availability, or internship note..."
                            className="mt-1"
                          />
                        </div>
                        {campusApplyMutation.isError ? (
                          <p className="text-xs text-red-700" role="alert">
                            {campusApplyMutation.error instanceof ApiError
                              ? campusApplyMutation.error.message
                              : "Could not submit campus application."}
                          </p>
                        ) : null}
                        <Button
                          type="button"
                          variant="accent"
                          disabled={campusApplyMutation.isPending}
                          onClick={() =>
                            campusApplyMutation.mutate({
                              jobId: detailQuery.data!.data.id,
                              coverNote: campusCoverNote,
                              contactPhone: campusContactPhone,
                            })
                          }
                        >
                          {campusApplyMutation.isPending
                            ? "Submitting Application..."
                            : "Apply with PathPilot Profile"}
                        </Button>
                      </>
                    )}
                  </div>
                )}
              </div>
            ) : null}

            {isStudent ? (
              <div className="rounded-xl border border-border p-3.5 space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-foreground">Track Application</h4>
                  <span className="text-[11px] text-muted-foreground">Self-reported status</span>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="modal-app-status">Application status</Label>
                    <Select
                      id="modal-app-status"
                      value={trackerStatus}
                      onChange={(e) => setTrackerStatus(e.target.value as ApplicationStatus)}
                      className="mt-1"
                    >
                      {APP_STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <Label htmlFor="modal-app-notes">Notes (optional)</Label>
                    <Input
                      id="modal-app-notes"
                      value={trackerNotes}
                      onChange={(e) => setTrackerNotes(e.target.value)}
                      placeholder="Referral, deadline, prep focus..."
                      className="mt-1"
                    />
                  </div>
                </div>

                {upsertAppMutation.isSuccess ? (
                  <p className="flex items-center gap-1.5 text-xs font-medium text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    Application status saved to PostgreSQL.
                  </p>
                ) : null}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  {detailQuery.data.data.apply_url ? (
                    <a
                      href={detailQuery.data.data.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={() => externalClickMutation.mutate(detailQuery.data!.data.id)}
                    >
                      <Button type="button" variant="outline">
                        Open Original Posting
                        <ExternalLink className="h-4 w-4" aria-hidden="true" />
                      </Button>
                    </a>
                  ) : (
                    <span className="text-xs text-muted-foreground">
                      Managed exclusively via PathPilot Campus Portal
                    </span>
                  )}

                  <Button
                    type="button"
                    variant="accent"
                    disabled={upsertAppMutation.isPending}
                    onClick={() =>
                      upsertAppMutation.mutate({
                        job_id: detailQuery.data!.data.id,
                        status: trackerStatus,
                        notes: trackerNotes.trim() || undefined,
                      })
                    }
                  >
                    {upsertAppMutation.isPending ? "Saving..." : "Save Application Status"}
                  </Button>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </Modal>
    </AppShell>
  );
}

export function JobsPage() {
  const { user, isInitializing } = useAuth();

  if (isInitializing) {
    return (
      <AppShell title="Job Discovery" mode={resolveWorkspaceMode(user?.role)}>
        <LoadingState rows={4} />
      </AppShell>
    );
  }

  if (!user || !user.is_verified) {
    return <PublicJobsPreviewShell />;
  }

  return <LiveJobsWorkspace />;
}
