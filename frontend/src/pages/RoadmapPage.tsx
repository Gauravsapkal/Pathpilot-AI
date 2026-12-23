import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, CheckCircle2, Clock, ExternalLink, Layers, Sparkles } from "lucide-react";
import * as React from "react";
import { useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { ApiError, type ApiEnvelope, apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";
import { type CareerSummary } from "@/pages/CareersPage";

interface RoadmapTask {
  id: string;
  order_index: number;
  title: string;
  task_type: "study" | "practice" | "project" | "prep";
  resource_urls: Array<{ title: string; url: string }>;
  is_completed: boolean;
  completed_at: string | null;
}

interface RoadmapMilestone {
  id: string;
  order_index: number;
  title: string;
  description: string;
  skills_covered: string[];
  estimated_hours: number;
  estimated_duration_label: string;
  status: string;
  tasks: RoadmapTask[];
}

interface Roadmap {
  id: string;
  career_id: string;
  career_slug: string;
  career_title: string;
  title: string;
  weekly_hours: number;
  completion_pct: number;
  status: string;
  created_at: string;
  updated_at: string;
  milestones: RoadmapMilestone[];
}

export function RoadmapPage() {
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();

  const [careerSlug, setCareerSlug] = React.useState(searchParams.get("career") ?? "data-analyst");
  const [weeklyHours, setWeeklyHours] = React.useState("10");
  const [selectedRoadmapId, setSelectedRoadmapId] = React.useState<string | null>(null);
  const [optimisticCompleted, setOptimisticCompleted] = React.useState<Record<string, boolean>>({});

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const roadmapsQuery = useQuery({
    queryKey: ["roadmaps-me"],
    queryFn: () => apiRequest<Roadmap[]>("/roadmaps/me"),
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      apiRequest<Roadmap>("/roadmaps/generate", {
        method: "POST",
        body: JSON.stringify({
          career_id: careerSlug,
          weekly_hours: Math.max(1, Math.min(60, Number(weeklyHours) || 10)),
        }),
      }),
    onSuccess: (res) => {
      setSelectedRoadmapId(res.data.id);
      void queryClient.invalidateQueries({ queryKey: ["roadmaps-me"] });
      void queryClient.invalidateQueries({ queryKey: ["progress-me"] });
    },
  });

  const toggleMutation = useMutation({
    mutationFn: ({
      roadmapId,
      taskId,
      isCompleted,
    }: {
      roadmapId: string;
      taskId: string;
      isCompleted: boolean;
    }) =>
      apiRequest<Roadmap>(`/roadmaps/${roadmapId}/tasks/${taskId}`, {
        method: "PATCH",
        body: JSON.stringify({ is_completed: isCompleted }),
      }),
    onMutate: ({ roadmapId, taskId, isCompleted }) => {
      void queryClient.cancelQueries({ queryKey: ["roadmaps-me"] });
      const previous = queryClient.getQueryData<ApiEnvelope<Roadmap[]>>(["roadmaps-me"]);
      queryClient.setQueryData<ApiEnvelope<Roadmap[]>>(["roadmaps-me"], (prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          data: prev.data.map((rm) =>
            rm.id !== roadmapId
              ? rm
              : {
                  ...rm,
                  milestones: rm.milestones.map((ms) => ({
                    ...ms,
                    tasks: ms.tasks.map((t) =>
                      t.id === taskId ? { ...t, is_completed: isCompleted } : t
                    ),
                  })),
                }
          ),
        };
      });
      return { previous };
    },
    onError: (_err, vars, context) => {
      setOptimisticCompleted((prev) => {
        const next = { ...prev };
        delete next[vars.taskId];
        return next;
      });
      if (context?.previous) {
        queryClient.setQueryData(["roadmaps-me"], context.previous);
      }
    },
    onSuccess: (res, vars) => {
      setOptimisticCompleted((prev) => {
        const next = { ...prev };
        delete next[vars.taskId];
        return next;
      });
      queryClient.setQueryData<ApiEnvelope<Roadmap[]>>(["roadmaps-me"], (prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          data: prev.data.map((r) => (r.id === res.data.id ? res.data : r)),
        };
      });
      void queryClient.invalidateQueries({ queryKey: ["progress-me"] });
    },
  });

  const careers = careersQuery.data?.data ?? [];
  const roadmaps = roadmapsQuery.data?.data ?? [];
  const activeRoadmap =
    roadmaps.find((r) => r.id === selectedRoadmapId) ?? roadmaps[0] ?? null;

  return (
    <AppShell title="Learning Roadmaps" mode="student">
      <Card className="border-indigo-100">
        <CardHeader>
          <CardTitle>Generate Personalized Learning Roadmap</CardTitle>
          <CardDescription>
            Tailored to your existing profile skills, missing skill priorities, and weekly study
            availability.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              generateMutation.mutate();
            }}
            className="grid gap-4 sm:grid-cols-12 sm:items-end"
          >
            <div className="space-y-1.5 sm:col-span-5">
              <Label htmlFor="rm-career">Target career</Label>
              <Select
                id="rm-career"
                value={careerSlug}
                onChange={(e) => setCareerSlug(e.target.value)}
              >
                {careers.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.title}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5 sm:col-span-3">
              <Label htmlFor="rm-hours">Study hours / week</Label>
              <Input
                id="rm-hours"
                type="number"
                min={1}
                max={60}
                value={weeklyHours}
                onChange={(e) => setWeeklyHours(e.target.value)}
              />
            </div>

            <div className="sm:col-span-4">
              <Button
                type="submit"
                variant="accent"
                className="w-full"
                disabled={generateMutation.isPending}
              >
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                {generateMutation.isPending ? "Generating..." : "Generate Roadmap"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {roadmapsQuery.isPending ? (
        <LoadingState rows={4} />
      ) : roadmapsQuery.isError ? (
        <ErrorState
          description={
            roadmapsQuery.error instanceof ApiError
              ? roadmapsQuery.error.message
              : "Could not load your roadmaps."
          }
          onRetry={() => void roadmapsQuery.refetch()}
        />
      ) : roadmaps.length === 0 ? (
        <EmptyState
          icon={<Layers className="h-6 w-6" />}
          title="No learning roadmaps yet"
          description="Choose a career and your weekly study hours above to generate a personalized step-by-step roadmap."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-4">
            <CardHeader>
              <CardTitle>Your Saved Roadmaps</CardTitle>
              <CardDescription>Persisted in PostgreSQL across sessions</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {roadmaps.map((rm) => {
                const selected = activeRoadmap?.id === rm.id;
                return (
                  <button
                    key={rm.id}
                    type="button"
                    onClick={() => setSelectedRoadmapId(rm.id)}
                    className={cn(
                      "w-full rounded-xl border p-3.5 text-left transition",
                      selected
                        ? "border-indigo-600 bg-indigo-50/70 dark:border-cyan-400/60 dark:bg-indigo-500/15"
                        : "border-border hover:bg-muted/40"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-foreground">{rm.career_title}</span>
                      <Badge variant={rm.completion_pct === 100 ? "success" : "default"}>
                        {rm.completion_pct}%
                      </Badge>
                    </div>
                    <Progress value={rm.completion_pct} label={rm.title} className="mt-2" />
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      {rm.weekly_hours} hrs/wk · {rm.milestones.length} milestones
                    </p>
                  </button>
                );
              })}
            </CardContent>
          </Card>

          {activeRoadmap ? (
            <div className="space-y-4 lg:col-span-8">
              <Card>
                <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <CardTitle className="font-display text-xl">{activeRoadmap.title}</CardTitle>
                    <CardDescription>
                      {activeRoadmap.weekly_hours} hrs/week pace · Status:{" "}
                      <span className="font-semibold capitalize">{activeRoadmap.status}</span>
                    </CardDescription>
                  </div>
                  <Badge variant={activeRoadmap.completion_pct === 100 ? "success" : "purple"}>
                    {activeRoadmap.completion_pct}% Complete
                  </Badge>
                </CardHeader>
                <CardContent>
                  <Progress
                    value={activeRoadmap.completion_pct}
                    label="Active roadmap completion"
                  />
                </CardContent>
              </Card>

              {activeRoadmap.milestones.map((milestone) => (
                <Card key={milestone.id}>
                  <CardHeader className="pb-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <CardTitle className="text-base">{milestone.title}</CardTitle>
                      <div className="flex items-center gap-2">
                        <Badge variant="secondary">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {milestone.estimated_duration_label}
                        </Badge>
                        <Badge
                          variant={
                            milestone.status === "completed"
                              ? "success"
                              : milestone.status === "in_progress"
                                ? "warning"
                                : "outline"
                          }
                          className="capitalize"
                        >
                          {milestone.status.replace("_", " ")}
                        </Badge>
                      </div>
                    </div>
                    <CardDescription>{milestone.description}</CardDescription>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {milestone.skills_covered.map((sk) => (
                        <Badge key={sk} variant="default">
                          {sk}
                        </Badge>
                      ))}
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-2.5">
                    {milestone.tasks.map((task) => {
                      const isChecked = optimisticCompleted[task.id] ?? task.is_completed;
                      return (
                      <div
                        key={task.id}
                        className={cn(
                          "flex flex-col gap-2 rounded-xl border px-3.5 py-3 text-sm sm:flex-row sm:items-center sm:justify-between",
                          isChecked ? "border-emerald-200 bg-emerald-50/40 dark:border-emerald-500/30 dark:bg-emerald-500/10" : "border-border"
                        )}
                      >
                        <label className="flex cursor-pointer items-start gap-3">
                          <Checkbox
                            className="mt-0.5"
                            checked={isChecked}
                            disabled={toggleMutation.isPending}
                            onChange={(e) => {
                              const nextVal = e.target.checked;
                              setOptimisticCompleted((prev) => ({
                                ...prev,
                                [task.id]: nextVal,
                              }));
                              toggleMutation.mutate({
                                roadmapId: activeRoadmap.id,
                                taskId: task.id,
                                isCompleted: nextVal,
                              });
                            }}
                          />
                          <span
                            className={cn(
                              "leading-snug",
                              isChecked && "text-muted-foreground line-through"
                            )}
                          >
                            {task.title}
                          </span>
                        </label>

                        <div className="flex flex-wrap items-center gap-2 pl-7 sm:pl-0">
                          <Badge variant="outline" className="capitalize">
                            {task.task_type}
                          </Badge>
                          {task.resource_urls.map((res) => (
                            <a
                              key={res.url}
                              href={res.url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs font-medium text-indigo-700 hover:underline"
                            >
                              <BookOpen className="h-3 w-3" aria-hidden="true" />
                              Resource
                              <ExternalLink className="h-3 w-3" aria-hidden="true" />
                            </a>
                          ))}
                          {isChecked ? (
                            <CheckCircle2
                              className="h-4 w-4 text-emerald-600"
                              aria-label="Completed"
                            />
                          ) : null}
                        </div>
                      </div>
                      );
                    })}
                  </CardContent>
                </Card>
              ))}
            </div>
          ) : null}
        </div>
      )}
    </AppShell>
  );
}
