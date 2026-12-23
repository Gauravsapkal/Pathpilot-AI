import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Award,
  CalendarClock,
  CheckCircle2,
  Download,
  ExternalLink,
  FileSpreadsheet,
  Megaphone,
  Phone,
  Plus,
  Trash2,
  Users,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { type TPOOpportunityItem } from "@/components/tpo/TpoOpportunityModal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, apiRequest, fetchWithAuth } from "@/lib/api";

export type CampusAppStatus =
  | "applied"
  | "shortlisted"
  | "round_1"
  | "round_2"
  | "hr"
  | "offered"
  | "rejected"
  | "withdrawn";

export interface TPOApplicantItem {
  id: string;
  job_id: string;
  user_id: string;
  full_name: string;
  email: string;
  contact_phone?: string | null;
  institution: string | null;
  branch: string | null;
  graduation_year: number | null;
  education_level: string | null;
  cgpa: number | null;
  active_backlogs: number | null;
  portfolio_slug: string | null;
  skills: string[];
  verified_skills_count: number;
  cover_note: string | null;
  status: CampusAppStatus;
  tpo_notes: string | null;
  applied_at: string;
}

export interface PlacementRoundItem {
  id: string;
  job_id: string;
  round_number: number;
  round_type: "ppt" | "online_assessment" | "technical" | "group_discussion" | "hr" | "custom";
  title: string;
  description: string | null;
  scheduled_at: string | null;
  venue: string | null;
  meeting_link: string | null;
  instructions: string | null;
  is_completed: boolean;
}

interface Props {
  opportunity: TPOOpportunityItem | null;
  isApproved: boolean;
  onClose: () => void;
}

const STAGE_OPTIONS: Array<{ value: Exclude<CampusAppStatus, "withdrawn">; label: string }> = [
  { value: "applied", label: "Applied" },
  { value: "shortlisted", label: "Shortlisted" },
  { value: "round_1", label: "Round 1" },
  { value: "round_2", label: "Round 2" },
  { value: "hr", label: "HR Round" },
  { value: "offered", label: "Offered" },
  { value: "rejected", label: "Rejected" },
];

export function TpoOpportunityManageModal({ opportunity, isApproved, onClose }: Props) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState("applicants");

  // Applicant filters
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [minCgpa, setMinCgpa] = useState("");
  const [sortBy, setSortBy] = useState("applied_at");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkStatus, setBulkStatus] = useState<Exclude<CampusAppStatus, "withdrawn">>("shortlisted");
  const [bulkNotes, setBulkNotes] = useState("");
  const [exportError, setExportError] = useState<string | null>(null);
  const [exportingFormat, setExportingFormat] = useState<"xlsx" | "csv" | null>(null);

  // Rounds form
  const [roundNumber, setRoundNumber] = useState("1");
  const [roundType, setRoundType] = useState<PlacementRoundItem["round_type"]>("ppt");
  const [roundTitle, setRoundTitle] = useState("");
  const [roundScheduledAt, setRoundScheduledAt] = useState("");
  const [roundVenue, setRoundVenue] = useState("");
  const [roundLink, setRoundLink] = useState("");
  const [roundInstructions, setRoundInstructions] = useState("");

  // Announcement form
  const [annAudience, setAnnAudience] = useState<
    "all_applicants" | "shortlisted_only" | "eligible_students"
  >("all_applicants");
  const [annTitle, setAnnTitle] = useState("");
  const [annMessage, setAnnMessage] = useState("");
  const [annEmail, setAnnEmail] = useState(false);
  const [annFeedback, setAnnFeedback] = useState<string | null>(null);

  const oppId = opportunity?.id ?? "";

  const applicantsQuery = useQuery({
    queryKey: ["tpo", "applicants", oppId, statusFilter, branchFilter, minCgpa, q, sortBy],
    queryFn: () => {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (branchFilter.trim()) params.set("branch", branchFilter.trim());
      if (minCgpa.trim()) params.set("min_cgpa", minCgpa.trim());
      if (q.trim()) params.set("q", q.trim());
      params.set("sort_by", sortBy);
      return apiRequest<TPOApplicantItem[]>(
        `/tpo/opportunities/${oppId}/applicants?${params.toString()}`
      );
    },
    enabled: Boolean(opportunity),
  });

  const roundsQuery = useQuery({
    queryKey: ["tpo", "rounds", oppId],
    queryFn: () => apiRequest<PlacementRoundItem[]>(`/tpo/opportunities/${oppId}/rounds`),
    enabled: Boolean(opportunity),
  });

  const updateStatusMutation = useMutation({
    mutationFn: ({
      appId,
      status,
    }: {
      appId: string;
      status: Exclude<CampusAppStatus, "withdrawn">;
    }) =>
      apiRequest<TPOApplicantItem>(`/tpo/opportunities/${oppId}/applicants/${appId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tpo", "applicants", oppId] });
      void queryClient.invalidateQueries({ queryKey: ["tpo", "dashboard"] });
    },
  });

  const bulkStatusMutation = useMutation({
    mutationFn: () =>
      apiRequest<TPOApplicantItem[]>(`/tpo/opportunities/${oppId}/applicants/bulk-status`, {
        method: "POST",
        body: JSON.stringify({
          application_ids: selectedIds,
          status: bulkStatus,
          tpo_notes: bulkNotes.trim() || null,
        }),
      }),
    onSuccess: () => {
      setSelectedIds([]);
      setBulkNotes("");
      void queryClient.invalidateQueries({ queryKey: ["tpo", "applicants", oppId] });
    },
  });

  const createRoundMutation = useMutation({
    mutationFn: () =>
      apiRequest<PlacementRoundItem>(`/tpo/opportunities/${oppId}/rounds`, {
        method: "POST",
        body: JSON.stringify({
          round_number: Number.parseInt(roundNumber, 10) || 1,
          round_type: roundType,
          title: roundTitle.trim(),
          scheduled_at: roundScheduledAt ? new Date(roundScheduledAt).toISOString() : null,
          venue: roundVenue.trim() || null,
          meeting_link: roundLink.trim() || null,
          instructions: roundInstructions.trim() || null,
        }),
      }),
    onSuccess: () => {
      setRoundTitle("");
      setRoundScheduledAt("");
      setRoundVenue("");
      setRoundLink("");
      setRoundInstructions("");
      setRoundNumber((prev) => String((Number.parseInt(prev, 10) || 1) + 1));
      void queryClient.invalidateQueries({ queryKey: ["tpo", "rounds", oppId] });
    },
  });

  const toggleRoundCompleteMutation = useMutation({
    mutationFn: ({ roundId, isCompleted }: { roundId: string; isCompleted: boolean }) =>
      apiRequest<PlacementRoundItem>(`/tpo/opportunities/${oppId}/rounds/${roundId}`, {
        method: "PATCH",
        body: JSON.stringify({ is_completed: isCompleted }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tpo", "rounds", oppId] });
    },
  });

  const deleteRoundMutation = useMutation({
    mutationFn: (roundId: string) =>
      apiRequest(`/tpo/opportunities/${oppId}/rounds/${roundId}`, { method: "DELETE" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["tpo", "rounds", oppId] });
    },
  });

  const announceMutation = useMutation({
    mutationFn: () =>
      apiRequest<{ recipients_notified: number; emails_dispatched: number }>(
        `/tpo/opportunities/${oppId}/announce`,
        {
          method: "POST",
          body: JSON.stringify({
            audience: annAudience,
            title: annTitle.trim(),
            message: annMessage.trim(),
            send_email: annEmail,
          }),
        }
      ),
    onSuccess: (res) => {
      setAnnTitle("");
      setAnnMessage("");
      setAnnFeedback(
        `Announcement sent to ${res.data.recipients_notified} student(s)${
          res.data.emails_dispatched > 0 ? ` (${res.data.emails_dispatched} emails)` : ""
        }.`
      );
    },
  });

  const handleExportRoster = async (format: "xlsx" | "csv") => {
    setExportError(null);
    setExportingFormat(format);
    try {
      const params = new URLSearchParams();
      params.set("format", format);
      if (statusFilter) params.set("status", statusFilter);
      if (branchFilter.trim()) params.set("branch", branchFilter.trim());
      if (minCgpa.trim()) params.set("min_cgpa", minCgpa.trim());
      if (q.trim()) params.set("q", q.trim());

      const resp = await fetchWithAuth(
        `/tpo/opportunities/${oppId}/applicants/export?${params.toString()}`,
        {
          accept:
            format === "csv"
              ? "text/csv"
              : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }
      );
      if (!resp.ok) {
        throw new Error(`Export failed (HTTP ${resp.status})`);
      }
      const blob = await resp.blob();
      const disposition = resp.headers.get("content-disposition") || "";
      const filenameMatch = disposition.match(/filename="?([^"]+)"?/i);
      const fallbackName = `applicants_${oppId.slice(0, 8)}.${format}`;
      const downloadName = filenameMatch?.[1] || fallbackName;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = downloadName;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(
        err instanceof Error ? err.message : `Could not export ${format.toUpperCase()} file.`
      );
    } finally {
      setExportingFormat(null);
    }
  };

  const applicants = applicantsQuery.data?.data ?? [];
  const rounds = roundsQuery.data?.data ?? [];

  return (
    <Modal
      open={Boolean(opportunity)}
      onClose={onClose}
      title={opportunity ? `Drive Management · ${opportunity.title}` : "Manage Drive"}
      description={
        opportunity
          ? `${opportunity.company} · ${opportunity.location}`
          : undefined
      }
      className="max-w-4xl"
    >
      <div className="space-y-4">
        <Tabs
          value={tab}
          onValueChange={setTab}
          items={[
            { id: "applicants", label: "Applicants Roster", count: applicants.length },
            { id: "rounds", label: "Rounds & Schedule", count: rounds.length },
            { id: "announce", label: "Send Announcement" },
          ]}
        />

        {tab === "applicants" ? (
          <div className="space-y-4">
            <div className="grid gap-2 sm:grid-cols-5">
              <Input
                aria-label="Search applicants"
                placeholder="Search name, email, mobile no., skill..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
                className="sm:col-span-2"
              />
              <Select
                aria-label="Filter applicants by stage"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="">All Stages</option>
                {STAGE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
                <option value="withdrawn">Withdrawn</option>
              </Select>
              <Input
                aria-label="Filter by branch"
                placeholder="Branch (e.g., CSE)"
                value={branchFilter}
                onChange={(e) => setBranchFilter(e.target.value)}
              />
              <div className="flex gap-1.5">
                <Input
                  aria-label="Min CGPA filter"
                  type="number"
                  step="0.1"
                  min="0"
                  max="10"
                  placeholder="Min CGPA"
                  value={minCgpa}
                  onChange={(e) => setMinCgpa(e.target.value)}
                />
                <Select
                  aria-label="Sort applicants"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                >
                  <option value="applied_at">Newest</option>
                  <option value="cgpa">CGPA</option>
                  <option value="name">Name</option>
                </Select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-3 py-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-medium text-muted-foreground">
                  {selectedIds.length} selected
                </span>
                <Select
                  aria-label="Bulk stage select"
                  value={bulkStatus}
                  onChange={(e) =>
                    setBulkStatus(e.target.value as Exclude<CampusAppStatus, "withdrawn">)
                  }
                  className="h-8 w-36 text-xs"
                >
                  {STAGE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
                <Input
                  aria-label="Bulk stage note"
                  placeholder="Optional note..."
                  value={bulkNotes}
                  onChange={(e) => setBulkNotes(e.target.value)}
                  className="h-8 w-44 text-xs"
                />
                <Button
                  type="button"
                  size="sm"
                  variant="accent"
                  disabled={!isApproved || selectedIds.length === 0 || bulkStatusMutation.isPending}
                  onClick={() => bulkStatusMutation.mutate()}
                >
                  Update Selected
                </Button>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Button
                  type="button"
                  size="sm"
                  variant="accent"
                  disabled={exportingFormat !== null}
                  onClick={() => void handleExportRoster("xlsx")}
                >
                  <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                  {exportingFormat === "xlsx" ? "Generating Excel..." : "Export Excel (.xlsx)"}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={exportingFormat !== null}
                  onClick={() => void handleExportRoster("csv")}
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  {exportingFormat === "csv" ? "Exporting..." : "CSV"}
                </Button>
              </div>
            </div>

            {exportError ? (
              <p className="text-xs text-red-600" role="alert">
                {exportError}
              </p>
            ) : null}

            {applicantsQuery.isPending ? (
              <LoadingState rows={3} />
            ) : applicantsQuery.isError ? (
              <ErrorState
                description="Could not load applicants for this drive."
                onRetry={() => void applicantsQuery.refetch()}
              />
            ) : applicants.length === 0 ? (
              <EmptyState
                icon={<Users className="h-6 w-6" aria-hidden="true" />}
                title="No campus applicants yet"
                description={
                  opportunity?.accept_portal_applications
                    ? "Verified students can apply directly using their PathPilot Profile once this drive is published."
                    : "Enable in-portal campus applications on this opportunity to collect applicants here."
                }
              />
            ) : (
              <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
                {applicants.map((app) => {
                  const checked = selectedIds.includes(app.id);
                  return (
                    <div
                      key={app.id}
                      className="flex flex-col gap-2 rounded-xl border border-border/80 bg-card/60 p-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="flex items-start gap-2.5">
                        <Checkbox
                          className="mt-1"
                          checked={checked}
                          disabled={app.status === "withdrawn"}
                          onChange={(e) =>
                            setSelectedIds((prev) =>
                              e.target.checked
                                ? [...prev, app.id]
                                : prev.filter((id) => id !== app.id)
                            )
                          }
                        />
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-semibold text-foreground">
                              {app.full_name}
                            </span>
                            <span className="text-muted-foreground">{app.email}</span>
                            {app.contact_phone ? (
                              <span className="inline-flex items-center gap-1 rounded-md border border-border/70 bg-background/70 px-1.5 py-0.5 text-[11px] font-medium text-foreground">
                                <Phone className="h-3 w-3 text-cyan-600 dark:text-cyan-400" aria-hidden="true" />
                                {app.contact_phone}
                              </span>
                            ) : (
                              <span className="text-[11px] text-muted-foreground">No mobile no.</span>
                            )}
                            {app.verified_skills_count > 0 ? (
                              <Badge variant="success" className="gap-1 text-[10px]">
                                <Award className="h-3 w-3" aria-hidden="true" />
                                {app.verified_skills_count} Verified Skill
                                {app.verified_skills_count > 1 ? "s" : ""}
                              </Badge>
                            ) : null}
                            {app.portfolio_slug ? (
                              <Link
                                to={`/portfolio/${app.portfolio_slug}`}
                                target="_blank"
                                className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                              >
                                Portfolio
                                <ExternalLink className="h-3 w-3" aria-hidden="true" />
                              </Link>
                            ) : null}
                          </div>
                          <p className="text-muted-foreground">
                            {[
                              app.branch,
                              app.graduation_year ? `Batch ${app.graduation_year}` : null,
                              app.cgpa !== null && app.cgpa !== undefined
                                ? `CGPA ${app.cgpa}`
                                : null,
                              app.active_backlogs !== null && app.active_backlogs !== undefined
                                ? `Backlogs ${app.active_backlogs}`
                                : null,
                            ]
                              .filter(Boolean)
                              .join(" · ") || "Profile summary attached"}
                          </p>
                          {app.skills.length > 0 ? (
                            <p className="text-muted-foreground">
                              Skills: {app.skills.slice(0, 6).join(", ")}
                            </p>
                          ) : null}
                          {app.cover_note ? (
                            <p className="italic text-foreground/80">"{app.cover_note}"</p>
                          ) : null}
                        </div>
                      </div>

                      <div className="flex items-center gap-2 self-end sm:self-center">
                        {app.status === "withdrawn" ? (
                          <Badge variant="secondary">Withdrawn</Badge>
                        ) : (
                          <Select
                            aria-label={`Stage for ${app.full_name}`}
                            value={app.status}
                            disabled={!isApproved || updateStatusMutation.isPending}
                            onChange={(e) =>
                              updateStatusMutation.mutate({
                                appId: app.id,
                                status: e.target.value as Exclude<CampusAppStatus, "withdrawn">,
                              })
                            }
                            className="h-8 w-36 text-xs"
                          >
                            {STAGE_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </Select>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ) : null}

        {tab === "rounds" ? (
          <div className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (roundTitle.trim()) {
                  createRoundMutation.mutate();
                }
              }}
              className="grid gap-3 rounded-xl border border-border bg-muted/20 p-3 sm:grid-cols-3"
            >
              <div className="space-y-1">
                <Label htmlFor="round-num">Round #</Label>
                <Input
                  id="round-num"
                  type="number"
                  min="1"
                  max="20"
                  value={roundNumber}
                  onChange={(e) => setRoundNumber(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="round-type">Round Type</Label>
                <Select
                  id="round-type"
                  value={roundType}
                  onChange={(e) =>
                    setRoundType(e.target.value as PlacementRoundItem["round_type"])
                  }
                >
                  <option value="ppt">Pre-Placement Talk (PPT)</option>
                  <option value="online_assessment">Online Assessment (OA)</option>
                  <option value="group_discussion">Group Discussion</option>
                  <option value="technical">Technical Interview</option>
                  <option value="hr">HR Interview</option>
                  <option value="custom">Custom Round</option>
                </Select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="round-title">Round Title *</Label>
                <Input
                  id="round-title"
                  placeholder="e.g., DSA Coding Assessment"
                  value={roundTitle}
                  onChange={(e) => setRoundTitle(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="round-date">Scheduled Date &amp; Time</Label>
                <Input
                  id="round-date"
                  type="datetime-local"
                  value={roundScheduledAt}
                  onChange={(e) => setRoundScheduledAt(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="round-venue">Venue</Label>
                <Input
                  id="round-venue"
                  placeholder="Auditorium / Block B Lab 3"
                  value={roundVenue}
                  onChange={(e) => setRoundVenue(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="round-link">Meeting / Test Link</Label>
                <Input
                  id="round-link"
                  type="url"
                  placeholder="https://meet.company.com/drive"
                  value={roundLink}
                  onChange={(e) => setRoundLink(e.target.value)}
                />
              </div>
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="round-instructions">Instructions</Label>
                <Input
                  id="round-instructions"
                  placeholder="Carry college ID card and laptop..."
                  value={roundInstructions}
                  onChange={(e) => setRoundInstructions(e.target.value)}
                />
              </div>
              <div className="flex items-end">
                <Button
                  type="submit"
                  variant="accent"
                  disabled={!isApproved || createRoundMutation.isPending}
                  className="w-full"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Add Round
                </Button>
              </div>
            </form>

            {roundsQuery.isPending ? (
              <LoadingState rows={2} />
            ) : rounds.length === 0 ? (
              <EmptyState
                icon={<CalendarClock className="h-6 w-6" aria-hidden="true" />}
                title="No rounds scheduled yet"
                description="Add PPT, online assessment, and interview rounds so applicants see the placement timeline."
              />
            ) : (
              <div className="space-y-2">
                {rounds.map((rnd) => (
                  <div
                    key={rnd.id}
                    className="flex flex-col gap-2 rounded-xl border border-border p-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={rnd.is_completed ? "success" : "secondary"}>
                          Round {rnd.round_number}
                        </Badge>
                        <span className="text-sm font-semibold text-foreground">{rnd.title}</span>
                        <Badge variant="outline" className="capitalize">
                          {rnd.round_type.replace(/_/g, " ")}
                        </Badge>
                      </div>
                      <p className="text-muted-foreground">
                        {rnd.scheduled_at
                          ? new Date(rnd.scheduled_at).toLocaleString()
                          : "Schedule TBA"}
                        {rnd.venue ? ` · Venue: ${rnd.venue}` : ""}
                      </p>
                      {rnd.instructions ? (
                        <p className="text-muted-foreground">{rnd.instructions}</p>
                      ) : null}
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant={rnd.is_completed ? "secondary" : "outline"}
                        disabled={!isApproved}
                        onClick={() =>
                          toggleRoundCompleteMutation.mutate({
                            roundId: rnd.id,
                            isCompleted: !rnd.is_completed,
                          })
                        }
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        {rnd.is_completed ? "Completed" : "Mark Done"}
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        disabled={!isApproved}
                        aria-label={`Delete round ${rnd.title}`}
                        onClick={() => deleteRoundMutation.mutate(rnd.id)}
                      >
                        <Trash2 className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : null}

        {tab === "announce" ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setAnnFeedback(null);
              if (annTitle.trim() && annMessage.trim()) {
                announceMutation.mutate();
              }
            }}
            className="space-y-3"
          >
            {annFeedback ? (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200">
                {annFeedback}
              </div>
            ) : null}
            {announceMutation.isError ? (
              <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
                {announceMutation.error instanceof ApiError
                  ? announceMutation.error.message
                  : "Could not send announcement."}
              </div>
            ) : null}
            <div className="space-y-1">
              <Label htmlFor="ann-audience">Target Audience</Label>
              <Select
                id="ann-audience"
                value={annAudience}
                onChange={(e) =>
                  setAnnAudience(
                    e.target.value as "all_applicants" | "shortlisted_only" | "eligible_students"
                  )
                }
              >
                <option value="all_applicants">All Active Applicants</option>
                <option value="shortlisted_only">Shortlisted &amp; Interviewing Candidates Only</option>
                <option value="eligible_students">All Eligible Campus Students</option>
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="ann-title">Announcement Subject *</Label>
              <Input
                id="ann-title"
                placeholder="e.g., Online Assessment Link & Reporting Instructions"
                value={annTitle}
                onChange={(e) => setAnnTitle(e.target.value)}
                required
                minLength={3}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ann-body">Message *</Label>
              <Textarea
                id="ann-body"
                rows={4}
                placeholder="Share reporting time, assessment link, or shortlist instructions..."
                value={annMessage}
                onChange={(e) => setAnnMessage(e.target.value)}
                required
                minLength={5}
              />
            </div>
            <label className="flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
              <Checkbox checked={annEmail} onChange={(e) => setAnnEmail(e.target.checked)} />
              <span>Also deliver transactional emails to students who enabled email alerts</span>
            </label>
            <Button
              type="submit"
              variant="accent"
              disabled={!isApproved || announceMutation.isPending}
            >
              <Megaphone className="h-4 w-4" aria-hidden="true" />
              {announceMutation.isPending ? "Sending..." : "Broadcast Announcement"}
            </Button>
          </form>
        ) : null}
      </div>
    </Modal>
  );
}
