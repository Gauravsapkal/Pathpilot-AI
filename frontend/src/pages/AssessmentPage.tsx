import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  History,
  RotateCcw,
  Save,
  Sparkles,
} from "lucide-react";
import * as React from "react";

import { AppShell } from "@/components/shared/AppShell";
import { ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";

export interface AssessmentOption {
  id: string;
  label: string;
  value: string;
  display_order: number;
}

export interface AssessmentQuestion {
  id: string;
  code: string;
  category: string;
  prompt: string;
  question_type: "single_choice" | "multi_select" | "rating_scale";
  is_required: boolean;
  min_rating: number | null;
  max_rating: number | null;
  max_selections: number | null;
  display_order: number;
  options: AssessmentOption[];
}

export interface AssessmentResult {
  id: string;
  assessment_id: string;
  domain_scores: Record<string, number>;
  top_domains: Array<{ domain: string; label: string; score: number }>;
  learning_profile: Record<string, string>;
  scoring_version: string;
  created_at: string;
}

export interface AssessmentDetail {
  id: string;
  status: "in_progress" | "submitted";
  current_step: number;
  started_at: string;
  submitted_at: string | null;
  answered_count: number;
  total_questions: number;
  responses: Array<{
    question_id: string;
    selected_option_ids: string[];
    rating_value: number | null;
    updated_at: string;
  }>;
  result: AssessmentResult | null;
}

interface AnswerDraft {
  selectedOptionIds: string[];
  ratingValue: number | null;
}

const DOMAIN_DISPLAY_NAMES: Record<string, string> = {
  programming: "Software & Programming",
  data_analytics: "Data & Analytics",
  ai_ml: "AI & Machine Learning",
  design_ux: "Design & Frontend UX",
  cybersecurity: "Cybersecurity",
  cloud_infra: "Cloud & Infrastructure",
  problem_solving: "Analytical Problem Solving",
  technical_building: "Technical Systems Building",
};

export function AssessmentPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = React.useState("wizard");
  const [activeAssessment, setActiveAssessment] = React.useState<AssessmentDetail | null>(null);
  const [stepIndex, setStepIndex] = React.useState(0);
  const [drafts, setDrafts] = React.useState<Record<string, AnswerDraft>>({});
  const [selectedResultId, setSelectedResultId] = React.useState<string | null>(null);
  const [feedbackMsg, setFeedbackMsg] = React.useState<string | null>(null);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const hasInitializedRef = React.useRef(false);

  const questionsQuery = useQuery({
    queryKey: ["assessment-questions"],
    queryFn: () => apiRequest<AssessmentQuestion[]>("/assessments/questions"),
  });

  const historyQuery = useQuery({
    queryKey: ["assessment-history"],
    queryFn: () => apiRequest<AssessmentDetail[]>("/assessments/me"),
  });

  const hydrateAssessment = React.useCallback((assessment: AssessmentDetail, totalQ: number) => {
    setActiveAssessment(assessment);
    const nextDrafts: Record<string, AnswerDraft> = {};
    for (const r of assessment.responses) {
      nextDrafts[r.question_id] = {
        selectedOptionIds: r.selected_option_ids,
        ratingValue: r.rating_value,
      };
    }
    setDrafts(nextDrafts);
    const clampedStep = Math.max(0, Math.min(Math.max(0, totalQ - 1), assessment.current_step));
    setStepIndex(clampedStep);
  }, []);

  const startMutation = useMutation({
    mutationFn: (forceNew: boolean) =>
      apiRequest<AssessmentDetail>("/assessments", {
        method: "POST",
        body: JSON.stringify({ force_new: forceNew }),
      }),
    onSuccess: (res) => {
      const total = questionsQuery.data?.data.length ?? res.data.total_questions;
      hydrateAssessment(res.data, total);
      setTab("wizard");
      setErrorMsg(null);
    },
  });

  React.useEffect(() => {
    if (questionsQuery.data && !hasInitializedRef.current) {
      hasInitializedRef.current = true;
      startMutation.mutate(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questionsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: ({
      assessmentId,
      nextStep,
      items,
    }: {
      assessmentId: string;
      nextStep: number;
      items: Array<{
        question_id: string;
        selected_option_ids: string[];
        rating_value: number | null;
      }>;
    }) =>
      apiRequest<AssessmentDetail>(`/assessments/${assessmentId}/responses`, {
        method: "PUT",
        body: JSON.stringify({ current_step: nextStep, responses: items }),
      }),
    onSuccess: (res) => {
      setActiveAssessment(res.data);
      void queryClient.invalidateQueries({ queryKey: ["assessment-history"] });
    },
  });

  const submitMutation = useMutation({
    mutationFn: (assessmentId: string) =>
      apiRequest<AssessmentDetail>(`/assessments/${assessmentId}/submit`, {
        method: "POST",
      }),
    onSuccess: (res) => {
      setActiveAssessment(null);
      setSelectedResultId(res.data.id);
      setTab("history");
      setFeedbackMsg("Assessment submitted and scored deterministically.");
      void queryClient.invalidateQueries({ queryKey: ["assessment-history"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiError ? err.message : "Failed to submit assessment.");
    },
  });

  const questions = questionsQuery.data?.data ?? [];
  const currentQuestion = questions[stepIndex];

  const isQuestionAnswered = (q: AssessmentQuestion | undefined): boolean => {
    if (!q) return false;
    const d = drafts[q.id];
    if (!d) return false;
    if (q.question_type === "rating_scale") return d.ratingValue !== null;
    return d.selectedOptionIds.length > 0;
  };

  const persistAllDrafts = async (nextStep: number): Promise<boolean> => {
    if (!activeAssessment) return false;
    const items = questions
      .filter((q) => isQuestionAnswered(q))
      .map((q) => {
        const d = drafts[q.id];
        return {
          question_id: q.id,
          selected_option_ids: d.selectedOptionIds,
          rating_value: d.ratingValue,
        };
      });

    if (items.length === 0) return true;
    try {
      await saveMutation.mutateAsync({
        assessmentId: activeAssessment.id,
        nextStep,
        items,
      });
      return true;
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Could not save responses.");
      return false;
    }
  };

  const handleNext = async () => {
    setErrorMsg(null);
    setFeedbackMsg(null);
    if (currentQuestion?.is_required && !isQuestionAnswered(currentQuestion)) {
      setErrorMsg("Please answer this question before moving to the next step.");
      return;
    }
    const nextIdx = Math.min(questions.length - 1, stepIndex + 1);
    const ok = await persistAllDrafts(nextIdx);
    if (ok) {
      setStepIndex(nextIdx);
    }
  };

  const handleSaveProgress = async () => {
    setErrorMsg(null);
    setFeedbackMsg(null);
    const ok = await persistAllDrafts(stepIndex);
    if (ok) {
      setFeedbackMsg("Progress saved to PostgreSQL. You can safely resume later.");
    }
  };

  const handleSubmit = async () => {
    if (!activeAssessment) return;
    setErrorMsg(null);
    setFeedbackMsg(null);
    if (currentQuestion?.is_required && !isQuestionAnswered(currentQuestion)) {
      setErrorMsg("Please answer this question before submitting.");
      return;
    }
    const saved = await persistAllDrafts(questions.length);
    if (!saved) return;
    submitMutation.mutate(activeAssessment.id);
  };

  const toggleSingleOption = (questionId: string, optionId: string) => {
    setErrorMsg(null);
    setDrafts((prev) => ({
      ...prev,
      [questionId]: { selectedOptionIds: [optionId], ratingValue: null },
    }));
  };

  const toggleMultiOption = (questionId: string, optionId: string, maxSel: number | null) => {
    setErrorMsg(null);
    setDrafts((prev) => {
      const current = prev[questionId]?.selectedOptionIds ?? [];
      if (current.includes(optionId)) {
        return {
          ...prev,
          [questionId]: {
            selectedOptionIds: current.filter((id) => id !== optionId),
            ratingValue: null,
          },
        };
      }
      if (maxSel && current.length >= maxSel) {
        setErrorMsg(`You can select up to ${maxSel} options for this question.`);
        return prev;
      }
      return {
        ...prev,
        [questionId]: { selectedOptionIds: [...current, optionId], ratingValue: null },
      };
    });
  };

  const setRating = (questionId: string, rating: number) => {
    setErrorMsg(null);
    setDrafts((prev) => ({
      ...prev,
      [questionId]: { selectedOptionIds: [], ratingValue: rating },
    }));
  };

  const historyItems = historyQuery.data?.data ?? [];
  const submittedHistory = historyItems.filter((item) => item.status === "submitted" && item.result);
  const inspectedRun =
    submittedHistory.find((item) => item.id === selectedResultId) ?? submittedHistory[0] ?? null;

  const answeredCount = questions.filter((q) => isQuestionAnswered(q)).length;
  const progressPct = questions.length > 0 ? Math.round((answeredCount / questions.length) * 100) : 0;

  if (questionsQuery.isPending) {
    return (
      <AppShell title="Career Assessment" mode="student">
        <LoadingState rows={5} />
      </AppShell>
    );
  }

  if (questionsQuery.isError) {
    return (
      <AppShell title="Career Assessment" mode="student">
        <ErrorState
          description={
            questionsQuery.error instanceof ApiError
              ? questionsQuery.error.message
              : "Could not load assessment questions."
          }
          onRetry={() => void questionsQuery.refetch()}
        />
      </AppShell>
    );
  }

  return (
    <AppShell title="Career Assessment" mode="student">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs
          value={tab}
          onValueChange={setTab}
          items={[
            { id: "wizard", label: "Active Assessment" },
            { id: "history", label: "Results & History", count: submittedHistory.length },
          ]}
        />

        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={startMutation.isPending}
          onClick={() => startMutation.mutate(true)}
        >
          <RotateCcw className="h-4 w-4" aria-hidden="true" />
          Start Fresh Assessment
        </Button>
      </div>

      {feedbackMsg ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-400" aria-hidden="true" />
          <span>{feedbackMsg}</span>
        </div>
      ) : null}

      {errorMsg ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-700 dark:text-red-400" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      ) : null}

      {tab === "wizard" && currentQuestion ? (
        <Card className="shadow-elevated">
          <CardHeader className="space-y-3 border-b border-border/80">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant="default">{currentQuestion.category}</Badge>
                <Badge variant="secondary">
                  Question {stepIndex + 1} of {questions.length}
                </Badge>
              </div>
              <span className="text-xs font-medium text-muted-foreground">
                {answeredCount} of {questions.length} answered ({progressPct}%)
              </span>
            </div>

            <Progress value={progressPct} label="Assessment completion progress" />

            <CardTitle className="pt-1 font-display text-xl leading-snug">
              {currentQuestion.prompt}
            </CardTitle>
            <CardDescription>
              {currentQuestion.question_type === "single_choice"
                ? "Choose the option that best reflects your preference."
                : currentQuestion.question_type === "multi_select"
                  ? `Select up to ${currentQuestion.max_selections ?? currentQuestion.options.length} options.`
                  : "Rate from 1 (Strongly Dislike) to 5 (Strongly Enjoy)."}
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-6 pt-6">
            {currentQuestion.question_type === "single_choice" ? (
              <div role="radiogroup" aria-label={currentQuestion.prompt} className="space-y-2.5">
                {currentQuestion.options.map((opt) => {
                  const selected =
                    drafts[currentQuestion.id]?.selectedOptionIds.includes(opt.id) ?? false;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      disabled={!activeAssessment}
                      onClick={() => toggleSingleOption(currentQuestion.id, opt.id)}
                      className={cn(
                        "flex w-full items-center justify-between gap-3 rounded-xl border px-4 py-3.5 text-left text-sm transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                        selected
                          ? "border-indigo-600 bg-indigo-50/70 font-medium text-indigo-950 shadow-sm dark:border-cyan-400/60 dark:bg-indigo-500/20 dark:text-indigo-100"
                          : "border-border bg-card hover:border-indigo-200 hover:bg-muted/40 dark:hover:border-indigo-400/40"
                      )}
                    >
                      <span>{opt.label}</span>
                      <span
                        className={cn(
                          "h-4 w-4 shrink-0 rounded-full border",
                          selected ? "border-4 border-indigo-600 bg-white dark:border-cyan-400 dark:bg-slate-950" : "border-input"
                        )}
                      />
                    </button>
                  );
                })}
              </div>
            ) : null}

            {currentQuestion.question_type === "multi_select" ? (
              <div className="grid gap-2.5 sm:grid-cols-2">
                {currentQuestion.options.map((opt) => {
                  const selected =
                    drafts[currentQuestion.id]?.selectedOptionIds.includes(opt.id) ?? false;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      role="checkbox"
                      aria-checked={selected}
                      onClick={() =>
                        toggleMultiOption(
                          currentQuestion.id,
                          opt.id,
                          currentQuestion.max_selections
                        )
                      }
                      className={cn(
                        "flex items-start justify-between gap-3 rounded-xl border px-4 py-3.5 text-left text-sm transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                        selected
                          ? "border-indigo-600 bg-indigo-50/70 font-medium text-indigo-950 shadow-sm dark:border-cyan-400/60 dark:bg-indigo-500/20 dark:text-indigo-100"
                          : "border-border bg-card hover:border-indigo-200 hover:bg-muted/40 dark:hover:border-indigo-400/40"
                      )}
                    >
                      <span>{opt.label}</span>
                      <span
                        className={cn(
                          "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border text-[10px] font-bold",
                          selected
                            ? "border-indigo-600 bg-indigo-600 text-white"
                            : "border-input bg-card"
                        )}
                      >
                        {selected ? "✓" : ""}
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : null}

            {currentQuestion.question_type === "rating_scale" ? (
              <div className="space-y-3">
                <div className="grid grid-cols-5 gap-2 sm:gap-3">
                  {[1, 2, 3, 4, 5].map((value) => {
                    const selected = drafts[currentQuestion.id]?.ratingValue === value;
                    return (
                      <button
                        key={value}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => setRating(currentQuestion.id, value)}
                        className={cn(
                          "flex flex-col items-center justify-center rounded-xl border py-4 text-center transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          selected
                            ? "border-indigo-600 bg-indigo-600 font-bold text-white shadow-sm"
                            : "border-border bg-card text-foreground hover:border-indigo-300 hover:bg-indigo-50/40 dark:hover:border-cyan-400/50 dark:hover:bg-indigo-500/15"
                        )}
                      >
                        <span className="font-display text-lg font-extrabold">{value}</span>
                      </button>
                    );
                  })}
                </div>
                <div className="flex flex-wrap justify-between gap-2 text-[11px] text-muted-foreground sm:text-xs">
                  <span>1 · Strongly Dislike</span>
                  <span>3 · Neutral</span>
                  <span>5 · Strongly Enjoy</span>
                </div>
              </div>
            ) : null}

            <div className="flex flex-col gap-3 border-t border-border pt-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={stepIndex === 0}
                  onClick={() => {
                    setErrorMsg(null);
                    setStepIndex((i) => Math.max(0, i - 1));
                  }}
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Previous
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={saveMutation.isPending}
                  onClick={() => void handleSaveProgress()}
                >
                  <Save className="h-4 w-4" aria-hidden="true" />
                  {saveMutation.isPending ? "Saving..." : "Save & Resume Later"}
                </Button>
              </div>

              {stepIndex < questions.length - 1 ? (
                <Button
                  type="button"
                  variant="accent"
                  disabled={!activeAssessment || saveMutation.isPending}
                  onClick={() => void handleNext()}
                >
                  Save &amp; Next
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              ) : (
                <Button
                  type="button"
                  variant="accent"
                  disabled={!activeAssessment || submitMutation.isPending}
                  onClick={() => void handleSubmit()}
                >
                  <ClipboardCheck className="h-4 w-4" aria-hidden="true" />
                  {submitMutation.isPending ? "Scoring..." : "Submit Assessment"}
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {tab === "history" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <History className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Submitted Runs
              </CardTitle>
              <CardDescription>
                Reproducible assessment snapshots stored in PostgreSQL.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {submittedHistory.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No submitted assessments yet. Complete the active assessment to see your scores.
                </p>
              ) : (
                submittedHistory.map((run) => {
                  const selected = inspectedRun?.id === run.id;
                  const top = run.result?.top_domains[0];
                  return (
                    <button
                      key={run.id}
                      type="button"
                      onClick={() => setSelectedResultId(run.id)}
                      className={cn(
                        "w-full rounded-xl border p-3.5 text-left transition",
                        selected
                          ? "border-indigo-600 bg-indigo-50/70 dark:border-cyan-400/60 dark:bg-indigo-500/15"
                          : "border-border hover:bg-muted/40"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-foreground">
                          {top ? top.label : "Assessment Run"}
                        </span>
                        <Badge variant="success">
                          {run.result?.scoring_version ?? "v1.0"}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">
                        Submitted{" "}
                        {run.submitted_at
                          ? new Date(run.submitted_at).toLocaleString()
                          : "Recently"}
                      </p>
                    </button>
                  );
                })
              )}
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-purple-600" aria-hidden="true" />
                Interest &amp; Aptitude Breakdown
              </CardTitle>
              <CardDescription>
                Normalized deterministic scores (0–100) across technical and problem-solving domains.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              {inspectedRun?.result ? (
                <>
                  <div className="flex flex-wrap gap-2">
                    {inspectedRun.result.top_domains.map((d) => (
                      <Badge key={d.domain} variant="purple">
                        Top: {d.label} ({d.score}%)
                      </Badge>
                    ))}
                  </div>

                  <div className="space-y-3">
                    {Object.entries(inspectedRun.result.domain_scores)
                      .sort((a, b) => b[1] - a[1])
                      .map(([domain, score]) => (
                        <div key={domain} className="space-y-1">
                          <div className="flex justify-between text-xs font-medium">
                            <span>{DOMAIN_DISPLAY_NAMES[domain] ?? domain}</span>
                            <span className="font-semibold text-indigo-700">{score}%</span>
                          </div>
                          <Progress value={score} label={domain} />
                        </div>
                      ))}
                  </div>

                  {Object.keys(inspectedRun.result.learning_profile).length > 0 ? (
                    <div className="rounded-xl border border-border bg-muted/35 p-4 text-xs">
                      <p className="font-semibold text-foreground">Learning &amp; Goal Summary</p>
                      {inspectedRun.result.learning_profile.learning_style ? (
                        <p className="mt-1 text-muted-foreground">
                          <strong>Learning Preference:</strong>{" "}
                          {inspectedRun.result.learning_profile.learning_style}
                        </p>
                      ) : null}
                      {inspectedRun.result.learning_profile.career_goal ? (
                        <p className="mt-1 text-muted-foreground">
                          <strong>Career Objective:</strong>{" "}
                          {inspectedRun.result.learning_profile.career_goal}
                        </p>
                      ) : null}
                    </div>
                  ) : null}
                </>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Select a submitted run or complete your assessment to view your domain scores.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      ) : null}
    </AppShell>
  );
}
