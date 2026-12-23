import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, CheckCircle2, ClipboardList, MessageCircleQuestion } from "lucide-react";
import * as React from "react";

import { AppShell } from "@/components/shared/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { type CareerSummary } from "@/pages/CareersPage";

type QuestionCategory = "technical" | "hr" | "behavioral";

interface InterviewQuestion {
  id: string;
  career_id: string | null;
  career_title: string | null;
  category: QuestionCategory;
  difficulty: "beginner" | "intermediate" | "advanced";
  question_text: string;
  guidance_points: string[];
}

interface InterviewSession {
  id: string;
  career_id: string | null;
  career_title: string | null;
  category: string;
  total_questions: number;
  average_self_rating: number | null;
  status: string;
  created_at: string;
  answers: Array<{
    id: string;
    question_id: string;
    question_text: string;
    category: QuestionCategory;
    answer_text: string;
    self_rating: number;
    feedback: string;
    guidance_points: string[];
  }>;
}

export function InterviewPrepPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = React.useState("practice");
  const [careerSlug, setCareerSlug] = React.useState("data-analyst");
  const [category, setCategory] = React.useState("");
  const [difficulty, setDifficulty] = React.useState("");

  const [answersDraft, setAnswersDraft] = React.useState<Record<string, string>>({});
  const [ratingsDraft, setRatingsDraft] = React.useState<Record<string, number>>({});
  const [latestSession, setLatestSession] = React.useState<InterviewSession | null>(null);

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const questionsQuery = useQuery({
    queryKey: ["interview-questions", careerSlug, category, difficulty],
    queryFn: () => {
      const params = new URLSearchParams();
      if (careerSlug) params.set("career_id", careerSlug);
      if (category) params.set("category", category);
      if (difficulty) params.set("difficulty", difficulty);
      const qs = params.toString();
      return apiRequest<InterviewQuestion[]>(`/interview/questions${qs ? `?${qs}` : ""}`);
    },
  });

  const sessionsQuery = useQuery({
    queryKey: ["interview-sessions"],
    queryFn: () => apiRequest<InterviewSession[]>("/interview/sessions"),
  });

  const submitSessionMutation = useMutation({
    mutationFn: (payload: {
      career_id?: string;
      category: string;
      answers: Array<{ question_id: string; answer_text: string; self_rating: number }>;
    }) =>
      apiRequest<InterviewSession>("/interview/sessions", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (res) => {
      setLatestSession(res.data);
      setAnswersDraft({});
      void queryClient.invalidateQueries({ queryKey: ["interview-sessions"] });
    },
  });

  const careers = careersQuery.data?.data ?? [];
  const questions = questionsQuery.data?.data ?? [];
  const sessions = sessionsQuery.data?.data ?? [];

  const answeredEntries = questions
    .filter((q) => (answersDraft[q.id] ?? "").trim().length >= 5)
    .map((q) => ({
      question_id: q.id,
      answer_text: (answersDraft[q.id] ?? "").trim(),
      self_rating: ratingsDraft[q.id] ?? 4,
    }));

  return (
    <AppShell title="Interview Preparation" mode="student">
      <Tabs
        value={tab}
        onValueChange={setTab}
        items={[
          { id: "practice", label: "Question Bank & Practice", count: questions.length },
          { id: "history", label: "Practice Sessions", count: sessions.length },
        ]}
      />

      {tab === "practice" ? (
        <div className="space-y-4">
          <Card>
            <CardContent className="grid gap-4 pt-5 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="int-career">Target career</Label>
                <Select
                  id="int-career"
                  value={careerSlug}
                  onChange={(e) => setCareerSlug(e.target.value)}
                >
                  <option value="">All Careers</option>
                  {careers.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.title}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="int-category">Category</Label>
                <Select
                  id="int-category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value="">All Categories</option>
                  <option value="technical">Technical</option>
                  <option value="hr">HR</option>
                  <option value="behavioral">Behavioral</option>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="int-diff">Difficulty</Label>
                <Select
                  id="int-diff"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                >
                  <option value="">All Levels</option>
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </Select>
              </div>
            </CardContent>
          </Card>

          {latestSession ? (
            <Card className="border-emerald-200 bg-emerald-50/40 dark:border-emerald-500/30 dark:bg-emerald-500/10">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base text-emerald-950 dark:text-emerald-100">
                  <CheckCircle2 className="h-5 w-5 text-emerald-700 dark:text-emerald-300" aria-hidden="true" />
                  Practice Session Saved ({latestSession.total_questions} answered · Avg Self-Rating{" "}
                  {latestSession.average_self_rating}/5)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5 text-sm">
                {latestSession.answers.map((ans) => (
                  <div
                    key={ans.id}
                    className="rounded-xl border border-emerald-200/80 bg-card/85 p-3.5 dark:border-emerald-500/25"
                  >
                    <p className="font-medium text-foreground">{ans.question_text}</p>
                    <p className="mt-1.5 text-xs leading-relaxed text-emerald-800 dark:text-emerald-200">
                      {ans.feedback}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}

          {questionsQuery.isPending ? (
            <LoadingState rows={4} />
          ) : questionsQuery.isError ? (
            <ErrorState
              description={
                questionsQuery.error instanceof ApiError
                  ? questionsQuery.error.message
                  : "Could not load interview questions."
              }
              onRetry={() => void questionsQuery.refetch()}
            />
          ) : questions.length === 0 ? (
            <EmptyState
              icon={<MessageCircleQuestion className="h-6 w-6" aria-hidden="true" />}
              title="No questions match those filters"
              description="Reset category or difficulty filters to practice curated questions."
              actionLabel="Show All Questions"
              onAction={() => {
                setCareerSlug("");
                setCategory("");
                setDifficulty("");
              }}
            />
          ) : (
            <div className="space-y-4">
              {questions.map((q) => (
                <Card key={q.id}>
                  <CardHeader className="pb-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="purple" className="capitalize">
                        {q.category}
                      </Badge>
                      <Badge variant="secondary" className="capitalize">
                        {q.difficulty}
                      </Badge>
                      <Badge variant="outline">{q.career_title}</Badge>
                    </div>
                    <CardTitle className="text-base leading-snug">{q.question_text}</CardTitle>
                    <CardDescription>
                      Key concepts to cover: {q.guidance_points.join(" · ")}
                    </CardDescription>
                  </CardHeader>

                  <CardContent className="space-y-3">
                    <div className="space-y-1.5">
                      <Label htmlFor={`ans-${q.id}`}>Your practice response</Label>
                      <textarea
                        id={`ans-${q.id}`}
                        rows={3}
                        value={answersDraft[q.id] ?? ""}
                        onChange={(e) =>
                          setAnswersDraft((prev) => ({ ...prev, [q.id]: e.target.value }))
                        }
                        placeholder="Write a structured response (at least 5 characters)..."
                        className="w-full rounded-xl border border-input bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                      />
                    </div>

                    <div className="flex items-center gap-3">
                      <Label htmlFor={`rate-${q.id}`}>Self-confidence rating (1–5)</Label>
                      <Select
                        id={`rate-${q.id}`}
                        value={String(ratingsDraft[q.id] ?? 4)}
                        onChange={(e) =>
                          setRatingsDraft((prev) => ({
                            ...prev,
                            [q.id]: Number(e.target.value),
                          }))
                        }
                        className="w-28"
                      >
                        <option value="1">1 / 5</option>
                        <option value="2">2 / 5</option>
                        <option value="3">3 / 5</option>
                        <option value="4">4 / 5</option>
                        <option value="5">5 / 5</option>
                      </Select>
                    </div>
                  </CardContent>
                </Card>
              ))}

              <div className="sticky bottom-3 flex flex-col gap-3 rounded-2xl border border-indigo-200 bg-card/95 p-4 shadow-elevated backdrop-blur dark:border-indigo-400/30 sm:bottom-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-sm font-medium text-foreground">
                  {answeredEntries.length} response(s) drafted for evaluation
                </p>
                <Button
                  type="button"
                  variant="accent"
                  className="w-full sm:w-auto"
                  disabled={answeredEntries.length === 0 || submitSessionMutation.isPending}
                  onClick={() =>
                    submitSessionMutation.mutate({
                      career_id: careerSlug || undefined,
                      category: category || "mixed",
                      answers: answeredEntries,
                    })
                  }
                >
                  <Award className="h-4 w-4" aria-hidden="true" />
                  {submitSessionMutation.isPending
                    ? "Evaluating..."
                    : "Submit Practice Session"}
                </Button>
              </div>
            </div>
          )}
        </div>
      ) : sessionsQuery.isPending ? (
        <LoadingState rows={3} />
      ) : sessions.length === 0 ? (
        <EmptyState
          icon={<ClipboardList className="h-6 w-6" aria-hidden="true" />}
          title="No practice sessions completed yet"
          description="Draft one or more answers in the Question Bank tab and click Submit Practice Session."
          actionLabel="Start Practicing"
          onAction={() => setTab("practice")}
        />
      ) : (
        <div className="space-y-4">
          {sessions.map((s) => (
            <Card key={s.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-base">
                      {s.career_title ?? "General"} ·{" "}
                      <span className="capitalize">{s.category}</span> Practice
                    </CardTitle>
                    <CardDescription>
                      {s.total_questions} question(s) answered ·{" "}
                      {new Date(s.created_at).toLocaleDateString()}
                    </CardDescription>
                  </div>
                  <Badge variant="success">Avg Rating: {s.average_self_rating ?? "-"}/5</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {s.answers.map((ans) => (
                  <div key={ans.id} className="rounded-xl border border-border p-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-foreground">{ans.question_text}</span>
                      <Badge variant="outline">{ans.self_rating}/5</Badge>
                    </div>
                    <p className="mt-1.5 text-xs text-muted-foreground">{ans.answer_text}</p>
                    <p className="mt-1.5 text-xs font-medium text-indigo-700">{ans.feedback}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
