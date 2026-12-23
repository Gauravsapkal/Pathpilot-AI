import {
  ArrowRight,
  Bot,
  Briefcase,
  CheckCircle2,
  Compass,
  FileSearch,
  GraduationCap,
  Layers,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { Link } from "react-router-dom";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";

const FEATURES = [
  {
    title: "Structured Career Assessment",
    description:
      "Evaluate technical interests, problem-solving style, and learning preferences with reproducible deterministic scoring.",
    icon: Compass,
  },
  {
    title: "Explainable Career Matching",
    description:
      "See exact skill, interest, and education compatibility breakdowns—no black-box randomness.",
    icon: Target,
  },
  {
    title: "Personalized Study Roadmaps",
    description:
      "Turn missing skills into month-by-month milestones adapted to your weekly study hours.",
    icon: Layers,
  },
  {
    title: "Verified Job Discovery",
    description:
      "Explore aggregated internships and entry-level roles from Himalayas, Greenhouse, Lever, and licensed feeds with original apply links.",
    icon: Briefcase,
  },
  {
    title: "Resume Skill Extraction",
    description:
      "Extract real text from PDF resumes with transparent skill-gap feedback and ephemeral privacy by default.",
    icon: FileSearch,
  },
  {
    title: "Consent-Gated AI Mentor",
    description:
      "Ask career, project, and interview questions with explicit opt-in privacy controls and clear fallback labeling.",
    icon: Bot,
  },
];

export function LandingPage() {
  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main id="main-content" className="flex-1">
        <section className="relative overflow-hidden border-b border-border/70 bg-gradient-to-b from-blue-500/10 via-cyan-500/5 to-transparent dark:from-blue-600/15 dark:via-cyan-500/5">
          <div className="animate-fade-in-up mx-auto grid max-w-7xl gap-10 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:items-center lg:px-8 lg:py-20">
            <div className="space-y-6 lg:col-span-7">
              <Badge variant="purple" className="px-3 py-1 text-xs">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Built for School, Diploma, UG &amp; Fresher Students
              </Badge>

              <h1 className="font-display text-3xl font-extrabold tracking-tight text-foreground sm:text-5xl">
                Your Skills. Your Potential.{" "}
                <span className="bg-gradient-to-r from-blue-600 via-indigo-600 to-cyan-500 bg-clip-text text-transparent dark:from-sky-400 dark:via-indigo-300 dark:to-cyan-300">
                  Your Career.
                </span>
              </h1>

              <p className="max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
                PathPilot AI helps students discover high-fit career paths, measure exact skill gaps,
                follow structured preparation roadmaps, and find real entry-level opportunities—with
                transparent recommendations and privacy-first design.
              </p>

              <div className="flex flex-wrap items-center gap-3">
                <Button asChild variant="accent" size="lg">
                  <Link to="/register">
                    Start Student Journey
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
                <Button asChild variant="outline" size="lg">
                  <Link to="/dashboard">Explore Student Demo</Link>
                </Button>
                <Button asChild variant="ghost" size="lg">
                  <Link to="/careers">Browse Careers</Link>
                </Button>
              </div>

              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs font-medium text-muted-foreground">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  Private student profiles by default
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  Explainable scoring &amp; original job links
                </span>
              </div>
            </div>

            <div className="lg:col-span-5">
              <Card className="border-indigo-100 shadow-elevated">
                <CardHeader className="border-b border-border/70 pb-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <GraduationCap className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                      <CardTitle>Career Fit Snapshot</CardTitle>
                    </div>
                    <Badge variant="demo">Demo Preview</Badge>
                  </div>
                  <CardDescription>
                    Sample deterministic breakdown (50% skills · 30% interests · 20% education)
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4 pt-5">
                  <div className="rounded-xl bg-indigo-50/70 p-4 dark:bg-indigo-500/15">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-foreground">Data Analyst</span>
                      <span className="font-display text-lg font-extrabold text-indigo-700 dark:text-cyan-300">
                        89% Fit
                      </span>
                    </div>
                    <Progress value={89} label="Data Analyst fit score" className="mt-2.5" />
                    <p className="mt-2 text-xs text-muted-foreground">
                      Matched: Python, Excel · Missing: SQL Window Functions, Power BI
                    </p>
                  </div>

                  <div className="space-y-2.5 text-sm">
                    <div className="flex items-center justify-between rounded-xl border border-border px-3.5 py-2.5">
                      <span className="font-medium">Software Developer</span>
                      <Badge variant="default">84% Fit</Badge>
                    </div>
                    <div className="flex items-center justify-between rounded-xl border border-border px-3.5 py-2.5">
                      <span className="font-medium">Frontend Developer</span>
                      <Badge variant="secondary">81% Fit</Badge>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <div className="max-w-2xl space-y-2">
            <Badge variant="default">Platform Architecture</Badge>
            <h2 className="font-display text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
              Everything required to go from classroom to first offer
            </h2>
            <p className="text-sm text-muted-foreground sm:text-base">
              Designed for clarity, accessibility, and honest AI guidance across every stage.
            </p>
          </div>

          <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <Card key={feature.title} className="hover:border-indigo-200 hover:shadow-elevated">
                  <CardHeader>
                    <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-secondary text-indigo-700">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <CardTitle>{feature.title}</CardTitle>
                    <CardDescription className="leading-relaxed">
                      {feature.description}
                    </CardDescription>
                  </CardHeader>
                </Card>
              );
            })}
          </div>
        </section>
      </main>

      <PublicFooter />
    </div>
  );
}
