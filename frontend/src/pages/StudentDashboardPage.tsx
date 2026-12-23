import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  BookOpen,
  Briefcase,
  CheckCircle2,
  Compass,
  History,
  Sparkles,
  Target,
} from "lucide-react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { DEMO_JOBS } from "@/data/demoData";
import { apiRequest } from "@/lib/api";
import { type RecommendationRun } from "@/pages/CareersPage";
import { type StudentProfileData } from "@/pages/ProfilePage";

interface CampusAppSummary {
  id: string;
  job_title: string;
  company: string;
  status: string;
}

interface ProgressSummary {
  profile_completion_pct: number;
  skill_count: number;
  assessment_count: number;
  latest_assessment_top_domain: string | null;
  active_roadmap_count: number;
  average_roadmap_completion_pct: number;
  completed_tasks_count: number;
  total_tasks_count: number;
  completed_projects_count: number;
  skill_progress_history: Array<{
    skill_name: string;
    previous_proficiency: string | null;
    new_proficiency: string;
    recorded_at: string;
  }>;
}

export function StudentDashboardPage() {
  const queryClient = useQueryClient();

  const profileQuery = useQuery({
    queryKey: ["student-profile-me"],
    queryFn: () => apiRequest<StudentProfileData>("/profiles/me"),
  });

  const recsQuery = useQuery({
    queryKey: ["recommendations-me"],
    queryFn: () => apiRequest<RecommendationRun[]>("/recommendations/me"),
  });

  const progressQuery = useQuery({
    queryKey: ["progress-me"],
    queryFn: () => apiRequest<ProgressSummary>("/progress/me"),
  });

  const campusAppsQuery = useQuery({
    queryKey: ["campus-applications-me"],
    queryFn: () => apiRequest<CampusAppSummary[]>("/campus-applications/me"),
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      apiRequest<RecommendationRun>("/recommendations/generate", {
        method: "POST",
      }),
    onSuccess: (res) => {
      queryClient.setQueryData(
        ["recommendations-me"],
        (prev: { data: RecommendationRun[] } | undefined) => ({
          data: [res.data, ...(prev?.data ?? [])],
          meta: res.meta,
        })
      );
    },
  });

  const profile = profileQuery.data?.data;
  const progress = progressQuery.data?.data;
  const latestRun = recsQuery.data?.data[0] ?? null;
  const topRecommendations = latestRun?.items.slice(0, 3) ?? [];
  const recentJobs = DEMO_JOBS.slice(0, 3);
  const completionPct = progress?.profile_completion_pct ?? profile?.completion_pct ?? 0;
  const roadmapPct = progress?.average_roadmap_completion_pct ?? 0;
  const targetRole =
    topRecommendations[0]?.career_title ??
    profile?.career_preferences.target_roles[0] ??
    "Generate Recommendations";

  return (
    <AppShell title="Student Dashboard" mode="student">
      {profile ? (
        <div className="glass-surface flex flex-col gap-2 rounded-2xl border border-blue-200/70 bg-blue-50/60 px-5 py-4 dark:border-cyan-400/20 dark:bg-blue-500/10 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="font-display text-lg font-bold text-foreground">
              Welcome, {profile.full_name}
            </p>
            <p className="text-xs text-muted-foreground">
              {profile.institution || "Add your institution in My Profile"} ·{" "}
              {progress?.skill_count ?? profile.skills.length} skills ·{" "}
              {progress?.assessment_count ?? 0} assessments ·{" "}
              {progress?.completed_projects_count ?? 0} projects
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm" variant="outline">
              <Link to="/skill-gaps">Skill Gaps</Link>
            </Button>
            <Button asChild size="sm" variant="outline">
              <Link to="/roadmap">Roadmaps</Link>
            </Button>
            {profile.portfolio_slug ? (
              <Button asChild size="sm" variant="outline">
                <Link to={`/portfolio/${profile.portfolio_slug}`}>
                  Share Portfolio
                </Link>
              </Button>
            ) : (
              <Button asChild size="sm" variant="outline">
                <Link to="/profile">Claim Portfolio URL</Link>
              </Button>
            )}
            <Button asChild size="sm" variant="accent">
              <Link to="/profile">Edit Profile</Link>
            </Button>
          </div>
        </div>
      ) : null}

      <section aria-label="Student summary metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Profile Completion</span>
              <Badge variant="success">Live DB</Badge>
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {profileQuery.isPending ? "..." : `${completionPct}%`}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Progress value={completionPct} label="Profile completion" />
            <Button asChild variant="ghost" size="sm" className="mt-2 h-7 px-0 text-indigo-700">
              <Link to="/profile">Update profile details</Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Top Recommended Fit</span>
              <Target className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-xl font-extrabold">{targetRole}</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              {topRecommendations[0]
                ? `Deterministic score: ${topRecommendations[0].total_score}%`
                : `Top domain: ${progress?.latest_assessment_top_domain ?? "Not assessed"}`}
            </p>
            <Button asChild variant="ghost" size="sm" className="mt-2 h-7 px-0 text-indigo-700">
              <Link to="/careers">Explore career catalog</Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Roadmap Progress</span>
              <BookOpen className="h-4 w-4 text-purple-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {roadmapPct}%
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Progress value={roadmapPct} label="Roadmap progress" />
            <p className="mt-2 text-xs text-muted-foreground">
              {progress?.completed_tasks_count ?? 0} of {progress?.total_tasks_count ?? 0} tasks
              completed
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Campus Applications</span>
              <Briefcase className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {campusAppsQuery.data?.data.length ?? 0} Active
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              {campusAppsQuery.data?.data[0]
                ? `Latest: ${campusAppsQuery.data.data[0].company} (${campusAppsQuery.data.data[0].status.replace(/_/g, " ")})`
                : `${DEMO_JOBS.length}+ campus & remote roles ready to explore.`}
            </p>
            <Button asChild variant="ghost" size="sm" className="mt-2 h-7 px-0 text-indigo-700 dark:text-cyan-300">
              <Link to="/jobs?tab=applications">View Campus Applications</Link>
            </Button>
          </CardContent>
        </Card>
      </section>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-6">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <CardTitle>Your Career Recommendations</CardTitle>
              <CardDescription>
                Weighted deterministic fit (50% skills · 30% interests · 20% education)
              </CardDescription>
            </div>
            <div className="flex flex-wrap gap-2 sm:shrink-0">
              <Button
                type="button"
                size="sm"
                variant="accent"
                disabled={generateMutation.isPending}
                onClick={() => generateMutation.mutate()}
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                {generateMutation.isPending ? "Running..." : "Refresh"}
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link to="/careers">
                  View All
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {topRecommendations.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-6 text-center">
                <p className="text-sm font-medium text-foreground">
                  No recommendations generated yet
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Click Refresh above or complete your Career Assessment to compute explainable fits.
                </p>
              </div>
            ) : (
              topRecommendations.map((rec) => (
                <div
                  key={rec.id}
                  className="rounded-xl border border-border bg-muted/25 p-3.5 transition hover:border-indigo-200"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <Compass className="h-4 w-4 shrink-0 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                      <span className="font-semibold text-foreground">{rec.career_title}</span>
                    </div>
                    <Badge variant="success" className="shrink-0 whitespace-nowrap">
                      #{rec.rank} · {rec.total_score}%
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs text-muted-foreground">{rec.explanation[0]}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-6">
          <CardHeader className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <CardTitle className="flex items-center gap-2">
                <History className="h-4 w-4 shrink-0 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                Skill Development History
              </CardTitle>
              <CardDescription>Live log of skills added or upgraded in PostgreSQL</CardDescription>
            </div>
            <Badge variant="success" className="shrink-0 whitespace-nowrap">
              Live DB
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {!progress || progress.skill_progress_history.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border p-6 text-center">
                <p className="text-sm font-medium text-foreground">No skill updates logged yet</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Add or upgrade skills in{" "}
                  <Link to="/profile" className="font-semibold text-indigo-600 underline">
                    My Profile
                  </Link>{" "}
                  to track your skill growth history.
                </p>
              </div>
            ) : (
              progress.skill_progress_history.slice(0, 5).map((entry, idx) => (
                <div
                  key={`${entry.skill_name}-${idx}`}
                  className="flex items-center justify-between rounded-xl border border-border px-3.5 py-2.5 text-sm"
                >
                  <div>
                    <p className="font-medium text-foreground">{entry.skill_name}</p>
                    <p className="text-xs capitalize text-muted-foreground">
                      {entry.previous_proficiency
                        ? `${entry.previous_proficiency} → ${entry.new_proficiency}`
                        : `Added at ${entry.new_proficiency}`}
                    </p>
                  </div>
                  <Badge variant="default" className="capitalize">
                    {entry.new_proficiency}
                  </Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <DemoBanner
        title="Job Discovery Shell Preview (Phase 7)"
        description="Your profile, recommendations, roadmaps, and skill history above are derived from PostgreSQL. Job feed cards below remain sample placeholders until Phase 7."
      />

      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Curated Opportunity Shell</CardTitle>
            <CardDescription>Sample layout for Phase 7 real-time job feeds</CardDescription>
          </div>
          <Button asChild variant="accent" size="sm">
            <Link to="/jobs">Explore Job Board</Link>
          </Button>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-3">
          {recentJobs.map((job) => (
            <div key={job.id} className="flex flex-col justify-between rounded-xl border border-border p-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="demo">Demo Listing</Badge>
                  <span className="text-xs font-semibold text-indigo-700 dark:text-cyan-300">
                    {job.matchPreview}% Fit
                  </span>
                </div>
                <h3 className="font-semibold text-foreground">{job.title}</h3>
                <p className="text-xs text-muted-foreground">
                  {job.company} · {job.location}
                </p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-border/70 pt-3 text-xs">
                <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {job.experienceLevel}
                </span>
                <Link to="/jobs" className="font-semibold text-indigo-600 hover:text-indigo-700 dark:text-cyan-300 dark:hover:text-cyan-200">
                  Inspect
                </Link>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </AppShell>
  );
}
