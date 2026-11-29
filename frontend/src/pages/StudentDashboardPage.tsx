import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, BookOpen, Briefcase, CheckCircle2, Compass, Sparkles, Target } from "lucide-react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { SkillProgressAreaChart } from "@/components/shared/Charts";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { DEMO_JOBS, DEMO_SKILL_PROGRESS_SERIES } from "@/data/demoData";
import { apiRequest } from "@/lib/api";
import { type RecommendationRun } from "@/pages/CareersPage";
import { type StudentProfileData } from "@/pages/ProfilePage";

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

  const generateMutation = useMutation({
    mutationFn: () =>
      apiRequest<RecommendationRun>("/recommendations/generate", {
        method: "POST",
      }),
    onSuccess: (res) => {
      queryClient.setQueryData(["recommendations-me"], (prev: { data: RecommendationRun[] } | undefined) => ({
        data: [res.data, ...(prev?.data ?? [])],
        meta: res.meta,
      }));
    },
  });

  const profile = profileQuery.data?.data;
  const latestRun = recsQuery.data?.data[0] ?? null;
  const topRecommendations = latestRun?.items.slice(0, 3) ?? [];
  const recentJobs = DEMO_JOBS.slice(0, 3);
  const completionPct = profile?.completion_pct ?? 0;
  const targetRole =
    topRecommendations[0]?.career_title ??
    profile?.career_preferences.target_roles[0] ??
    "Generate Recommendations";
  const weeklyHours = profile?.career_preferences.weekly_study_hours ?? 8;

  return (
    <AppShell title="Student Dashboard" mode="student">
      {profile ? (
        <div className="flex flex-col gap-2 rounded-2xl border border-indigo-100 bg-indigo-50/60 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="font-display text-lg font-bold text-foreground">
              Welcome, {profile.full_name}
            </p>
            <p className="text-xs text-muted-foreground">
              {profile.institution || "Add your institution in My Profile"} ·{" "}
              {profile.skills.length} skills saved
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild size="sm" variant="outline">
              <Link to="/assessment">Career Assessment</Link>
            </Button>
            <Button asChild size="sm" variant="accent">
              <Link to="/profile">Edit Student Profile</Link>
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
                : `Saved skills: ${profile?.skills.length ?? 0}`}
            </p>
            <Button asChild variant="ghost" size="sm" className="mt-2 h-7 px-0 text-indigo-700">
              <Link to="/careers">Explore career catalog</Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Weekly Study Goal</span>
              <BookOpen className="h-4 w-4 text-purple-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {weeklyHours} hrs/wk
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Interactive learning roadmaps connect in Phase 6.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Job Discovery Shell</span>
              <Briefcase className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {DEMO_JOBS.length} Sample Roles
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Real provider sync activates in Phase 7.
            </p>
            <Button asChild variant="ghost" size="sm" className="mt-2 h-7 px-0 text-indigo-700">
              <Link to="/jobs">Open Job Discovery</Link>
            </Button>
          </CardContent>
        </Card>
      </section>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-6">
          <CardHeader className="flex flex-row items-start justify-between gap-2">
            <div>
              <CardTitle>Your Career Recommendations</CardTitle>
              <CardDescription>
                Weighted deterministic fit (50% skills · 30% interests · 20% education)
              </CardDescription>
            </div>
            <div className="flex gap-2">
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
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Compass className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                      <span className="font-semibold text-foreground">{rec.career_title}</span>
                    </div>
                    <Badge variant="success">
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
          <CardHeader className="flex flex-row items-start justify-between gap-2">
            <div>
              <CardTitle>Skill Readiness Progression</CardTitle>
              <CardDescription>Sample weekly trend (Demo Preview Chart)</CardDescription>
            </div>
            <Badge variant="demo">Demo Chart</Badge>
          </CardHeader>
          <CardContent>
            <SkillProgressAreaChart data={DEMO_SKILL_PROGRESS_SERIES} />
          </CardContent>
        </Card>
      </div>

      <DemoBanner
        title="Job Discovery Shell Preview (Phase 7)"
        description="Your profile and career recommendations above are computed live in PostgreSQL/Python. Job feed cards below remain sample placeholders until Phase 7."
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
                  <span className="text-xs font-semibold text-indigo-700">
                    {job.matchPreview}% Fit
                  </span>
                </div>
                <h3 className="font-semibold text-foreground">{job.title}</h3>
                <p className="text-xs text-muted-foreground">
                  {job.company} · {job.location}
                </p>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-border/70 pt-3 text-xs">
                <span className="inline-flex items-center gap-1 text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {job.experienceLevel}
                </span>
                <Link to="/jobs" className="font-semibold text-indigo-600 hover:text-indigo-700">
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
