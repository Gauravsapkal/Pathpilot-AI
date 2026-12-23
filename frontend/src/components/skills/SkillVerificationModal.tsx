import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, CheckCircle2, Clock, Sparkles, XCircle } from "lucide-react";
import { useEffect, useState } from "react";

import { ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { ApiError, apiRequest } from "@/lib/api";

interface SkillQuizQuestionPublic {
  id: string;
  question_text: string;
  options: string[];
  difficulty: string;
  order_index: number;
}

interface SkillQuizDetail {
  quiz_id: string;
  skill_slug: string;
  skill_name: string;
  title: string;
  time_limit_seconds: number;
  pass_threshold_pct: number;
  is_verified: boolean;
  questions: SkillQuizQuestionPublic[];
}

interface SkillQuizResultPayload {
  attempt_id: string;
  skill_slug: string;
  skill_name: string;
  score_pct: number;
  correct_count: number;
  total_questions: number;
  pass_threshold_pct: number;
  passed: boolean;
  skill_verified: boolean;
  feedback: Array<{
    question_id: string;
    question_text: string;
    selected_index: number | null;
    correct_index: number;
    is_correct: boolean;
    explanation: string;
  }>;
  completed_at: string;
}

interface Props {
  skillSlug: string | null;
  onClose: () => void;
  onVerified?: () => void;
}

function formatSeconds(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function SkillVerificationModal({ skillSlug, onClose, onVerified }: Props) {
  const queryClient = useQueryClient();
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [startedAt, setStartedAt] = useState<string | null>(null);
  const [secondsLeft, setSecondsLeft] = useState<number>(300);
  const [result, setResult] = useState<SkillQuizResultPayload | null>(null);

  const quizQuery = useQuery({
    queryKey: ["skill-quiz", skillSlug],
    queryFn: () =>
      apiRequest<SkillQuizDetail>(`/skills/${encodeURIComponent(skillSlug ?? "")}/quiz`),
    enabled: Boolean(skillSlug),
  });

  useEffect(() => {
    if (!skillSlug) {
      setAnswers({});
      setResult(null);
      return;
    }
    if (quizQuery.data?.data) {
      setAnswers({});
      setResult(null);
      setStartedAt(new Date().toISOString());
      setSecondsLeft(quizQuery.data.data.time_limit_seconds || 300);
    }
  }, [skillSlug, quizQuery.data]);

  useEffect(() => {
    if (!skillSlug || result || !quizQuery.data?.data) return;
    const timer = window.setInterval(() => {
      setSecondsLeft((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [skillSlug, result, quizQuery.data]);

  const submitMutation = useMutation({
    mutationFn: () =>
      apiRequest<SkillQuizResultPayload>(
        `/skills/${encodeURIComponent(skillSlug ?? "")}/quiz/submit`,
        {
          method: "POST",
          body: JSON.stringify({
            answers,
            started_at: startedAt,
          }),
        }
      ),
    onSuccess: (res) => {
      setResult(res.data);
      void queryClient.invalidateQueries({ queryKey: ["student-profile-me"] });
      void queryClient.invalidateQueries({ queryKey: ["skills-quizzes"] });
      void queryClient.invalidateQueries({ queryKey: ["skill-gaps"] });
      if (res.data.passed && onVerified) {
        onVerified();
      }
    },
  });

  const quiz = quizQuery.data?.data;
  const answeredCount = quiz ? quiz.questions.filter((q) => answers[q.id] !== undefined).length : 0;

  return (
    <Modal
      open={Boolean(skillSlug)}
      onClose={onClose}
      title={quiz ? quiz.title : "Skill Verification Assessment"}
      description={
        quiz
          ? `Pass threshold: ${quiz.pass_threshold_pct}% · Earn a Verified ${quiz.skill_name} badge visible on your public portfolio & TPO drives`
          : "Loading assessment questions..."
      }
      className="max-w-3xl"
    >
      {quizQuery.isPending ? (
        <LoadingState rows={4} />
      ) : quizQuery.isError || !quiz ? (
        <ErrorState
          description={
            quizQuery.error instanceof ApiError
              ? quizQuery.error.message
              : "Could not load skill quiz."
          }
          onRetry={() => void quizQuery.refetch()}
        />
      ) : result ? (
        <div className="space-y-4">
          <div
            className={`rounded-2xl border p-4 ${
              result.passed
                ? "border-emerald-200 bg-emerald-50 text-emerald-950 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
                : "border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-200"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {result.passed ? (
                  <Award className="h-5 w-5 text-emerald-700" aria-hidden="true" />
                ) : (
                  <Sparkles className="h-5 w-5 text-amber-700" aria-hidden="true" />
                )}
                <p className="font-display text-base font-bold">
                  {result.passed
                    ? `Passed! ${result.skill_name} Verified (${result.score_pct}%)`
                    : `Score: ${result.score_pct}% (Need ${result.pass_threshold_pct}% to verify)`}
                </p>
              </div>
              <Badge variant={result.passed ? "success" : "warning"}>
                {result.correct_count} / {result.total_questions} Correct
              </Badge>
            </div>
            <p className="mt-1 text-xs">
              {result.passed
                ? "Your Verified Skill badge is now active across your Student Profile, Public Portfolio, and TPO Applicant Roster."
                : "Review the explanations below and retake whenever you are ready."}
            </p>
          </div>

          <div className="space-y-3">
            {result.feedback.map((item, idx) => (
              <div
                key={item.question_id}
                className="rounded-xl border border-border bg-card/70 p-3.5 text-xs space-y-1.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="font-semibold text-foreground">
                    Q{idx + 1}. {item.question_text}
                  </p>
                  {item.is_correct ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                  ) : (
                    <XCircle className="h-4 w-4 shrink-0 text-red-600" aria-hidden="true" />
                  )}
                </div>
                <p className="text-muted-foreground">{item.explanation}</p>
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            {!result.passed ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setResult(null);
                  setAnswers({});
                  setStartedAt(new Date().toISOString());
                  setSecondsLeft(quiz.time_limit_seconds || 300);
                }}
              >
                Retake Assessment
              </Button>
            ) : null}
            <Button type="button" variant="accent" onClick={onClose}>
              Done
            </Button>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-3.5 py-2 text-xs">
            <span className="font-medium text-foreground">
              Answered {answeredCount} of {quiz.questions.length}
            </span>
            <Badge variant={secondsLeft < 60 ? "warning" : "secondary"} className="gap-1">
              <Clock className="h-3.5 w-3.5" aria-hidden="true" />
              {formatSeconds(secondsLeft)}
            </Badge>
          </div>

          <div className="space-y-4">
            {quiz.questions.map((q, qIdx) => (
              <div
                key={q.id}
                className="rounded-xl border border-border/80 bg-card/70 p-4 space-y-2.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-foreground">
                    {qIdx + 1}. {q.question_text}
                  </p>
                  <Badge variant="outline" className="capitalize shrink-0">
                    {q.difficulty}
                  </Badge>
                </div>
                <div className="space-y-1.5">
                  {q.options.map((opt, optIdx) => {
                    const selected = answers[q.id] === optIdx;
                    return (
                      <label
                        key={`${q.id}-${optIdx}`}
                        className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 text-xs transition ${
                          selected
                            ? "border-indigo-500 bg-indigo-50/70 text-indigo-950 dark:bg-indigo-500/15 dark:text-foreground"
                            : "border-border hover:bg-muted/40"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`quiz-q-${q.id}`}
                          checked={selected}
                          onChange={() =>
                            setAnswers((prev) => ({
                              ...prev,
                              [q.id]: optIdx,
                            }))
                          }
                        />
                        <span>{opt}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          {submitMutation.isError ? (
            <p className="text-xs text-red-700" role="alert">
              {submitMutation.error instanceof ApiError
                ? submitMutation.error.message
                : "Could not submit assessment."}
            </p>
          ) : null}

          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="button"
              variant="accent"
              disabled={submitMutation.isPending || answeredCount === 0}
              onClick={() => submitMutation.mutate()}
            >
              {submitMutation.isPending ? "Grading..." : "Submit Assessment"}
            </Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
