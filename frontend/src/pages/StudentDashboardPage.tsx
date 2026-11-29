import { ArrowUpRight, BookOpen, Briefcase, CheckCircle2, Compass, Target } from "lucide-react";
import { Link } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { SkillProgressAreaChart } from "@/components/shared/Charts";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  DEMO_CAREERS,
  DEMO_JOBS,
  DEMO_SKILL_PROGRESS_SERIES,
  DEMO_STUDENT_PROFILE,
} from "@/data/demoData";

export function StudentDashboardPage() {
  const topCareers = DEMO_CAREERS.slice(0, 3);
  const recentJobs = DEMO_JOBS.slice(0, 3);

  return (
    <AppShell title="Student Dashboard" mode="student">
      <DemoBanner />

      <section aria-label="Student summary metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Profile Completion</span>
              <Badge variant="demo">Demo</Badge>
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {DEMO_STUDENT_PROFILE.profileCompletion}%
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Progress value={DEMO_STUDENT_PROFILE.profileCompletion} label="Profile completion" />
            <p className="mt-2 text-xs text-muted-foreground">
              {DEMO_STUDENT_PROFILE.educationLevel}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Target Career Track</span>
              <Target className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-xl font-extrabold">
              {DEMO_STUDENT_PROFILE.targetCareer}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Top match score: <strong className="text-indigo-700">89% (Demo)</strong>
            </p>
            <Button asChild variant="ghost" size="sm" className="mt-2 h-7 px-0 text-indigo-700">
              <Link to="/careers">Compare careers</Link>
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
              {DEMO_STUDENT_PROFILE.roadmapCompletion}%
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Progress value={DEMO_STUDENT_PROFILE.roadmapCompletion} label="Roadmap progress" />
            <p className="mt-2 text-xs text-muted-foreground">
              {DEMO_STUDENT_PROFILE.weeklyStudyHours} hrs/week study target
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription className="flex items-center justify-between">
              <span>Sample Job Matches</span>
              <Briefcase className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            </CardDescription>
            <CardTitle className="font-display text-2xl font-extrabold">
              {DEMO_JOBS.length} Preview Roles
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
        <Card className="lg:col-span-7">
          <CardHeader className="flex flex-row items-start justify-between gap-2">
            <div>
              <CardTitle>Skill Readiness Progression</CardTitle>
              <CardDescription>
                Weekly preparation trend across Python, SQL, and Analytics (Demo Data)
              </CardDescription>
            </div>
            <Badge variant="demo">Demo Chart</Badge>
          </CardHeader>
          <CardContent>
            <SkillProgressAreaChart data={DEMO_SKILL_PROGRESS_SERIES} />
          </CardContent>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader className="flex flex-row items-start justify-between gap-2">
            <div>
              <CardTitle>Top Career Recommendations</CardTitle>
              <CardDescription>Explainable match scores preview</CardDescription>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link to="/careers">
                All Careers
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {topCareers.map((career) => (
              <div
                key={career.id}
                className="rounded-xl border border-border bg-muted/25 p-3.5 transition hover:border-indigo-200"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Compass className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                    <span className="font-semibold text-foreground">{career.title}</span>
                  </div>
                  <Badge variant="default">{career.matchScore}% Match</Badge>
                </div>
                <p className="mt-1.5 text-xs text-muted-foreground">{career.summary}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Curated Opportunity Shell</CardTitle>
            <CardDescription>
              Preview cards showing attribution, work mode, and skill overlap
            </CardDescription>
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
