import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileText,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  Wand2,
} from "lucide-react";
import * as React from "react";

import {
  type ResumeAutofillData,
  ResumeAutofillModal,
} from "@/components/profile/ResumeAutofillModal";
import { ResumeBuilderStudio } from "@/components/resume/ResumeBuilderStudio";
import { AppShell } from "@/components/shared/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { type CareerSummary } from "@/pages/CareersPage";

export interface ResumeSectionDiagnostic {
  section: string;
  status: "strong" | "needs_work" | "missing";
  summary: string;
  recommendation: string;
}

export interface MissingSkillRecommendation {
  skill: string;
  priority: "core" | "recommended";
  integration_tip: string;
}

export interface BulletUpgradeSuggestion {
  original: string;
  improved: string;
  reason: string;
}

export interface ResumeProReport {
  document_verdict: string;
  overall_score: number;
  role_skill_match_pct: number;
  section_completeness_pct: number;
  impact_strength_pct: number;
  ats_readability_pct: number;
  word_count: number;
  quantified_bullets_count: number;
  section_diagnostics: ResumeSectionDiagnostic[];
  missing_skill_plan: MissingSkillRecommendation[];
  bullet_upgrades: BulletUpgradeSuggestion[];
  professional_summary_draft: string;
}

export interface ResumeAnalysisItem {
  id: string;
  file_name: string;
  target_career_id: string | null;
  target_career_title: string | null;
  extracted_skills: string[];
  extracted_education: string[];
  extracted_projects: string[];
  missing_keywords: string[];
  suggestions: string[];
  keyword_overlap_pct: number;
  pdf_retained: boolean;
  retention_notice: string;
  autofill_preview?: ResumeAutofillData | null;
  pro_report?: ResumeProReport | null;
  methodology_note: string;
  created_at: string;
}

export function ResumePage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [careerSlug, setCareerSlug] = React.useState("data-analyst");
  const [retainPdf, setRetainPdf] = React.useState(false);
  const [clientError, setClientError] = React.useState<string | null>(null);
  const [activeId, setActiveId] = React.useState<string | null>(null);
  const [autofillOpen, setAutofillOpen] = React.useState(false);
  const [autofillBanner, setAutofillBanner] = React.useState<string | null>(null);
  const [activeTab, setActiveTab] = React.useState("analyze");
  const [selectedMissingToIntegrate, setSelectedMissingToIntegrate] = React.useState<string[]>([]);

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const analysesQuery = useQuery({
    queryKey: ["resume-analyses"],
    queryFn: () => apiRequest<ResumeAnalysisItem[]>("/resumes/analyses"),
  });

  const analyzeMutation = useMutation({
    mutationFn: async () => {
      if (!selectedFile) {
        throw new Error("Please select a PDF resume first");
      }
      const formData = new FormData();
      formData.append("file", selectedFile);
      if (careerSlug) {
        formData.append("target_career_id", careerSlug);
      }
      formData.append("retain_pdf", retainPdf ? "true" : "false");
      return apiRequest<ResumeAnalysisItem>("/resumes/analyze", {
        method: "POST",
        body: formData,
      });
    },
    onSuccess: (res) => {
      setClientError(null);
      setSelectedFile(null);
      setActiveId(res.data.id);
      void queryClient.invalidateQueries({ queryKey: ["resume-analyses"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiRequest<void>(`/resumes/analyses/${id}`, { method: "DELETE" }),
    onSuccess: (_res, deletedId) => {
      if (activeId === deletedId) {
        setActiveId(null);
      }
      void queryClient.invalidateQueries({ queryKey: ["resume-analyses"] });
    },
  });

  const careers = careersQuery.data?.data ?? [];
  const analyses = analysesQuery.data?.data ?? [];
  const displayed = analyses.find((a) => a.id === activeId) ?? analyses[0] ?? null;

  React.useEffect(() => {
    if (displayed?.missing_keywords) {
      setSelectedMissingToIntegrate(displayed.missing_keywords.slice(0, 4));
    } else {
      setSelectedMissingToIntegrate([]);
    }
  }, [displayed?.id, displayed?.missing_keywords]);

  const toggleIntegrateSkill = (skill: string) => {
    setSelectedMissingToIntegrate((prev) =>
      prev.includes(skill) ? prev.filter((s) => s !== skill) : [...prev, skill]
    );
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setClientError(null);
    const file = e.target.files?.[0] ?? null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      setClientError("Only PDF (.pdf) or Word (.docx) resume files are supported.");
      setSelectedFile(null);
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setClientError("Selected resume exceeds the 5 MB limit.");
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  return (
    <AppShell title="Resume Analyser & Creator" mode="student">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={activeTab}
          onValueChange={setActiveTab}
          items={[
            { id: "analyze", label: "Resume Analyzer & Audit" },
            { id: "creator", label: "AI Resume Creator & Tailor" },
          ]}
        />
        {displayed ? (
          <Button
            type="button"
            variant="accent"
            size="sm"
            onClick={() => setActiveTab(activeTab === "analyze" ? "creator" : "analyze")}
          >
            <Wand2 className="h-4 w-4" aria-hidden="true" />
            {activeTab === "analyze"
              ? "Open Resume Creator with Audit"
              : "Back to Analyzer"}
          </Button>
        ) : null}
      </div>

      {activeTab === "creator" ? (
        <ResumeBuilderStudio
          analysis={displayed}
          careers={careers}
          defaultCareerSlug={careerSlug}
          initialSelectedSkills={selectedMissingToIntegrate}
          onSyncedToProfile={(msg) => setAutofillBanner(msg)}
        />
      ) : (
        <>
          <div className="flex items-start gap-2.5 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 text-sm text-emerald-950 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-100">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-300" aria-hidden="true" />
            <div>
              <p className="font-semibold">Ephemeral PDF Processing &amp; Resume Gatekeeper</p>
              <p className="text-xs text-emerald-900/90 dark:text-emerald-200/85">
                Files are validated (`%PDF-` / `.docx`, max 5 MB), checked to reject question papers
                or non-resumes, extracted in memory via PyMuPDF + spaCy, and immediately discarded
                unless you explicitly opt into private storage.
              </p>
            </div>
          </div>

      <Card>
        <CardHeader>
          <CardTitle>Upload Resume PDF for Skill & Section Analysis</CardTitle>
          <CardDescription>
            Compare extracted skills and sections against your target career requirements.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!selectedFile) {
                setClientError("Please select a valid PDF file before analyzing.");
                return;
              }
              analyzeMutation.mutate();
            }}
            className="space-y-4"
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="resume-file">Resume File (.pdf or .docx, max 5 MB)</Label>
                <input
                  id="resume-file"
                  type="file"
                  accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                  onChange={handleFileChange}
                  className="block w-full rounded-xl border border-input bg-card/80 px-3 py-2 text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-primary/10 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-primary hover:file:bg-primary/20"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="resume-career">Target career benchmark</Label>
                <Select
                  id="resume-career"
                  value={careerSlug}
                  onChange={(e) => setCareerSlug(e.target.value)}
                >
                  <option value="">General Extraction Only</option>
                  {careers.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.title}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <label className="flex cursor-pointer items-start gap-2.5 text-sm">
              <Checkbox
                className="mt-0.5"
                checked={retainPdf}
                disabled={!user?.ai_data_consent}
                onChange={(e) => setRetainPdf(e.target.checked)}
              />
              <span className="text-xs text-muted-foreground">
                Retain encrypted PDF copy in private object storage (optional; disabled unless AI &
                Data Consent is enabled in Settings).
              </span>
            </label>

            {clientError || analyzeMutation.isError ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600 dark:text-red-300" />
                <span>
                  {clientError ||
                    (analyzeMutation.error instanceof ApiError
                      ? analyzeMutation.error.message
                      : "Resume analysis failed.")}
                </span>
              </div>
            ) : null}

            <Button type="submit" variant="accent" disabled={analyzeMutation.isPending}>
              <UploadCloud className="h-4 w-4" aria-hidden="true" />
              {analyzeMutation.isPending ? "Extracting & Analyzing..." : "Analyze Resume PDF"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {analysesQuery.isPending ? (
        <LoadingState rows={4} />
      ) : analysesQuery.isError ? (
        <ErrorState
          description="Could not load saved resume analyses."
          onRetry={() => void analysesQuery.refetch()}
        />
      ) : analyses.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-6 w-6" aria-hidden="true" />}
          title="No resume analyses yet"
          description="Upload a text-based PDF resume above to inspect extracted skills, missing keywords, and improvement suggestions."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-4">
            <CardHeader>
              <CardTitle>Analysis History</CardTitle>
              <CardDescription>Saved structured summaries (PostgreSQL)</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {analyses.map((item) => (
                <div
                  key={item.id}
                  className={`flex items-center justify-between gap-2 rounded-xl border p-3 transition ${
                    displayed?.id === item.id
                      ? "border-primary/50 bg-primary/10 ring-1 ring-primary/20 dark:bg-primary/20"
                      : "border-border hover:bg-muted/40"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setActiveId(item.id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <p className="truncate text-sm font-semibold text-foreground">
                      {item.file_name}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {item.target_career_title ?? "General"} · {item.keyword_overlap_pct}% overlap
                    </p>
                  </button>
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    aria-label={`Delete analysis ${item.file_name}`}
                    disabled={deleteMutation.isPending}
                    onClick={() => deleteMutation.mutate(item.id)}
                  >
                    <Trash2 className="h-4 w-4 text-rose-600" aria-hidden="true" />
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>

          {displayed ? (
            <Card className="lg:col-span-8">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle>{displayed.file_name}</CardTitle>
                    <CardDescription>
                      {displayed.target_career_title
                        ? `Benchmark: ${displayed.target_career_title}`
                        : "General skill extraction"}
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={displayed.pdf_retained ? "purple" : "success"}>
                      {displayed.pdf_retained ? "Privately Retained" : "Ephemeral (Discarded)"}
                    </Badge>
                    <Badge variant="default">
                      {displayed.keyword_overlap_pct}% Keyword Coverage
                    </Badge>
                    {displayed.autofill_preview ? (
                      <Button
                        type="button"
                        size="sm"
                        variant="accent"
                        onClick={() => {
                          setAutofillBanner(null);
                          setAutofillOpen(true);
                        }}
                      >
                        <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                        Review &amp; Autofill Profile
                      </Button>
                    ) : null}
                  </div>
                </div>
              </CardHeader>

              <CardContent className="space-y-5">
                {autofillBanner ? (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-3.5 py-2.5 text-xs text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-200">
                    {autofillBanner}
                  </div>
                ) : null}
                <div>
                  <Progress
                    value={displayed.keyword_overlap_pct}
                    label="Canonical keyword coverage"
                  />
                  <p className="mt-1.5 text-xs text-muted-foreground">
                    {displayed.methodology_note}
                  </p>
                  <p className="mt-1 flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    {displayed.retention_notice}
                  </p>
                </div>

                {displayed.pro_report ? (
                  <div className="space-y-4 rounded-2xl border border-border/80 bg-muted/25 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Professional Resume Audit
                        </p>
                        <h4 className="font-display text-base font-bold text-foreground">
                          {displayed.pro_report.document_verdict}
                        </h4>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant="purple">
                          Overall {displayed.pro_report.overall_score}/100
                        </Badge>
                        <Badge variant="outline">
                          {displayed.pro_report.word_count} words ·{" "}
                          {displayed.pro_report.quantified_bullets_count} metric(s)
                        </Badge>
                      </div>
                    </div>

                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      <Progress
                        value={displayed.pro_report.role_skill_match_pct}
                        label="Role Skill Match"
                      />
                      <Progress
                        value={displayed.pro_report.section_completeness_pct}
                        label="Section Completeness"
                      />
                      <Progress
                        value={displayed.pro_report.impact_strength_pct}
                        label="Impact & Metrics"
                      />
                      <Progress
                        value={displayed.pro_report.ats_readability_pct}
                        label="ATS Readability"
                      />
                    </div>

                    <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                      {displayed.pro_report.section_diagnostics.map((sec) => (
                        <div
                          key={sec.section}
                          className="rounded-xl border border-border/70 bg-card/70 p-3 text-xs"
                        >
                          <div className="flex items-center justify-between gap-1.5">
                            <span className="font-semibold text-foreground">{sec.section}</span>
                            <Badge
                              variant={
                                sec.status === "strong"
                                  ? "success"
                                  : sec.status === "needs_work"
                                    ? "warning"
                                    : "danger"
                              }
                            >
                              {sec.status === "needs_work" ? "Improve" : sec.status}
                            </Badge>
                          </div>
                          <p className="mt-1 text-muted-foreground">{sec.summary}</p>
                          <p className="mt-1 text-[11px] font-medium text-foreground/85">
                            {sec.recommendation}
                          </p>
                        </div>
                      ))}
                    </div>

                    {displayed.pro_report.bullet_upgrades.length > 0 ? (
                      <div className="space-y-2">
                        <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Before → After Impact Bullet Rewrites
                        </p>
                        {displayed.pro_report.bullet_upgrades.map((up, idx) => (
                          <div
                            key={idx}
                            className="space-y-1.5 rounded-xl border border-border/70 bg-card/75 p-3 text-xs"
                          >
                            <p className="text-muted-foreground line-through">
                              Before: {up.original}
                            </p>
                            <p className="font-medium text-emerald-700 dark:text-emerald-300">
                              After: {up.improved}
                            </p>
                            <p className="text-[11px] text-muted-foreground">{up.reason}</p>
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ) : null}

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <h4 className="text-sm font-semibold text-foreground">
                      Extracted Skills ({displayed.extracted_skills.length})
                    </h4>
                    <div className="flex flex-wrap gap-1.5">
                      {displayed.extracted_skills.length > 0 ? (
                        displayed.extracted_skills.map((sk) => (
                          <Badge key={sk} variant="success">
                            {sk}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-xs text-muted-foreground">
                          No canonical skills matched in text.
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="space-y-2">
                    <h4 className="text-sm font-semibold text-foreground">
                      Missing Target Keywords ({displayed.missing_keywords.length})
                    </h4>
                    <div className="flex flex-wrap gap-1.5">
                      {displayed.missing_keywords.length > 0 ? (
                        displayed.missing_keywords.map((sk) => {
                          const picked = selectedMissingToIntegrate.includes(sk);
                          return (
                            <button
                              key={sk}
                              type="button"
                              onClick={() => toggleIntegrateSkill(sk)}
                              title="Click to toggle integration in Resume Creator"
                              className="focus:outline-none"
                            >
                              <Badge variant={picked ? "purple" : "warning"}>
                                {picked ? `✓ ${sk}` : `+ ${sk}`}
                              </Badge>
                            </button>
                          );
                        })
                      ) : (
                        <span className="text-xs text-muted-foreground">
                          No missing career skills identified.
                        </span>
                      )}
                    </div>
                    {displayed.missing_keywords.length > 0 ? (
                      <Button
                        type="button"
                        size="sm"
                        variant="accent"
                        onClick={() => setActiveTab("creator")}
                        className="mt-1"
                      >
                        <Wand2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Integrate {selectedMissingToIntegrate.length} Selected Skill(s) in Resume
                        Creator
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    ) : null}
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <h4 className="text-sm font-semibold text-foreground">Education Signals</h4>
                    {displayed.extracted_education.length > 0 ? (
                      <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                        {displayed.extracted_education.map((ed) => (
                          <li key={ed}>{ed}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-muted-foreground">No education lines detected.</p>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <h4 className="text-sm font-semibold text-foreground">Project Highlights</h4>
                    {displayed.extracted_projects.length > 0 ? (
                      <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                        {displayed.extracted_projects.map((pr) => (
                          <li key={pr}>{pr}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-xs text-muted-foreground">No project bullets detected.</p>
                    )}
                  </div>
                </div>

                <div className="space-y-2 rounded-xl border border-indigo-200/70 bg-indigo-50/50 p-4 dark:border-indigo-400/25 dark:bg-indigo-500/10">
                  <h4 className="text-sm font-semibold text-indigo-950 dark:text-indigo-100">
                    Concrete Improvement Suggestions
                  </h4>
                  <ul className="list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-indigo-900 dark:text-indigo-200/90">
                    {displayed.suggestions.map((sug) => (
                      <li key={sug}>{sug}</li>
                    ))}
                  </ul>
                </div>
              </CardContent>
            </Card>
          ) : null}
        </div>
      )}

      <ResumeAutofillModal
        open={autofillOpen}
        onClose={() => setAutofillOpen(false)}
        initialData={displayed?.autofill_preview ?? null}
        onApplied={(updated) => {
          setAutofillBanner(
            `Applied extracted resume details to your Student Profile (${updated.completion_pct}% complete).`
          );
        }}
      />
        </>
      )}
    </AppShell>
  );
}
