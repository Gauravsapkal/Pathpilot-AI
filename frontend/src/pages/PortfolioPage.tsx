import { useQuery } from "@tanstack/react-query";
import {
  Award,
  Briefcase,
  CheckCircle2,
  ExternalLink,
  FolderGit2,
  GraduationCap,
  MapPin,
  Sparkles,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { EmptyState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiRequest } from "@/lib/api";

interface PublicPortfolioData {
  portfolio_slug: string;
  full_name: string;
  education_level: string;
  institution: string | null;
  branch: string | null;
  graduation_year: number | null;
  location: string | null;
  interests: string[];
  experience: Array<{ role: string; organization: string; duration: string }>;
  skills: Array<{
    slug: string;
    name: string;
    proficiency: "beginner" | "intermediate" | "advanced";
    is_verified: boolean;
    verified_at: string | null;
  }>;
  projects: Array<{
    id: string;
    title: string;
    description: string;
    technologies: string[];
    status: string;
    github_url: string | null;
    completed_milestones: string[];
    source: "tracker" | "profile";
  }>;
  verified_skills_count: number;
  updated_at: string;
}

export function PortfolioPage() {
  const { slug = "" } = useParams<{ slug: string }>();

  const portfolioQuery = useQuery({
    queryKey: ["public-portfolio", slug],
    queryFn: () =>
      apiRequest<PublicPortfolioData>(`/portfolio/${encodeURIComponent(slug)}`, {
        skipAuthRefresh: true,
      }),
    enabled: Boolean(slug),
    retry: false,
  });

  const data = portfolioQuery.data?.data;

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="animate-fade-in-up mx-auto w-full max-w-5xl flex-1 space-y-6 px-3 py-6 min-[360px]:px-4 sm:px-6 sm:py-10"
      >
        {portfolioQuery.isPending ? (
          <LoadingState rows={4} />
        ) : portfolioQuery.isError || !data ? (
          <EmptyState
            icon={<Sparkles className="h-6 w-6" aria-hidden="true" />}
            title="Portfolio Not Found"
            description={
              portfolioQuery.error instanceof ApiError
                ? portfolioQuery.error.message
                : "No public student portfolio matches this URL."
            }
            actionLabel="Explore PathPilot AI"
            onAction={() => {
              window.location.href = "/";
            }}
          />
        ) : (
          <>
            <Card className="glass-surface overflow-hidden border-indigo-200/70 dark:border-cyan-400/25">
              <CardHeader className="space-y-3 bg-gradient-to-r from-indigo-50/70 via-cyan-50/40 to-transparent dark:from-indigo-950/40 dark:via-cyan-950/20">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge variant="purple" className="gap-1">
                    <Sparkles className="h-3 w-3" aria-hidden="true" />
                    PathPilot Verified Student Portfolio
                  </Badge>
                  {data.verified_skills_count > 0 ? (
                    <Badge variant="success" className="gap-1">
                      <Award className="h-3.5 w-3.5" aria-hidden="true" />
                      {data.verified_skills_count} Verified Skill
                      {data.verified_skills_count > 1 ? "s" : ""}
                    </Badge>
                  ) : null}
                </div>
                <CardTitle className="font-display text-2xl font-extrabold text-foreground sm:text-3xl">
                  {data.full_name}
                </CardTitle>
                <CardDescription className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm">
                  {data.institution ? (
                    <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
                      <GraduationCap className="h-4 w-4 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                      {data.institution}
                    </span>
                  ) : null}
                  {data.branch ? (
                    <span>
                      {data.branch}
                      {data.graduation_year ? ` · Class of ${data.graduation_year}` : ""}
                    </span>
                  ) : data.graduation_year ? (
                    <span>Class of {data.graduation_year}</span>
                  ) : null}
                  {data.location ? (
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                      {data.location}
                    </span>
                  ) : null}
                </CardDescription>
              </CardHeader>
              {data.interests.length > 0 ? (
                <CardContent className="flex flex-wrap items-center gap-2 pt-4">
                  <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Focus Areas:
                  </span>
                  {data.interests.map((item) => (
                    <Badge key={item} variant="secondary">
                      {item}
                    </Badge>
                  ))}
                </CardContent>
              ) : null}
            </Card>

            <section className="space-y-3" aria-label="Skills">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-xl font-bold text-foreground">
                  Technical Skills
                </h2>
                <span className="text-xs text-muted-foreground">
                  {data.skills.length} showcased skills
                </span>
              </div>
              {data.skills.length === 0 ? (
                <Card>
                  <CardContent className="py-6 text-sm text-muted-foreground">
                    No public skills listed yet.
                  </CardContent>
                </Card>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {data.skills.map((skill) => (
                    <Card key={skill.slug}>
                      <CardContent className="flex items-center justify-between gap-2 py-3.5">
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-semibold text-foreground">{skill.name}</p>
                          <p className="text-xs capitalize text-muted-foreground">
                            {skill.proficiency}
                          </p>
                        </div>
                        {skill.is_verified ? (
                          <Badge variant="success" className="shrink-0 gap-1 whitespace-nowrap">
                            <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                            Verified
                          </Badge>
                        ) : (
                          <Badge variant="outline" className="shrink-0 whitespace-nowrap">
                            Self-Declared
                          </Badge>
                        )}
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}
            </section>

            <section className="space-y-3" aria-label="Portfolio Projects">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-xl font-bold text-foreground">
                  Portfolio Projects
                </h2>
                <span className="text-xs text-muted-foreground">
                  {data.projects.length} public project{data.projects.length === 1 ? "" : "s"}
                </span>
              </div>
              {data.projects.length === 0 ? (
                <Card>
                  <CardContent className="py-6 text-sm text-muted-foreground">
                    No portfolio projects marked public yet.
                  </CardContent>
                </Card>
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  {data.projects.map((proj) => (
                    <Card key={proj.id}>
                      <CardHeader>
                        <div className="flex items-start justify-between gap-2">
                          <CardTitle className="flex items-center gap-2 text-base">
                            <FolderGit2 className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                            {proj.title}
                          </CardTitle>
                          <Badge variant="secondary" className="capitalize">
                            {proj.status.replace(/_/g, " ")}
                          </Badge>
                        </div>
                        {proj.description ? (
                          <CardDescription>{proj.description}</CardDescription>
                        ) : null}
                      </CardHeader>
                      <CardContent className="space-y-3">
                        {proj.technologies.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5">
                            {proj.technologies.map((tech) => (
                              <Badge key={tech} variant="outline">
                                {tech}
                              </Badge>
                            ))}
                          </div>
                        ) : null}
                        {proj.completed_milestones.length > 0 ? (
                          <p className="text-xs text-emerald-700 dark:text-emerald-300">
                            ✓ {proj.completed_milestones.length} verified milestone
                            {proj.completed_milestones.length > 1 ? "s" : ""} completed
                          </p>
                        ) : null}
                        {proj.github_url ? (
                          <a
                            href={proj.github_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline"
                          >
                            View Repository / Evidence
                            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                          </a>
                        ) : null}
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}
            </section>

            {data.experience.length > 0 ? (
              <section className="space-y-3" aria-label="Experience">
                <h2 className="font-display text-xl font-bold text-foreground">
                  Experience &amp; Internships
                </h2>
                <div className="grid gap-3 md:grid-cols-2">
                  {data.experience.map((exp, idx) => (
                    <Card key={`${exp.role}-${idx}`}>
                      <CardHeader className="py-4">
                        <CardTitle className="flex items-center gap-2 text-base">
                          <Briefcase className="h-4 w-4 text-cyan-600" aria-hidden="true" />
                          {exp.role}
                        </CardTitle>
                        <CardDescription>
                          {exp.organization}
                          {exp.duration ? ` · ${exp.duration}` : ""}
                        </CardDescription>
                      </CardHeader>
                    </Card>
                  ))}
                </div>
              </section>
            ) : null}

            <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-border bg-card/60 px-5 py-4 text-xs text-muted-foreground">
              <span>Built with PathPilot AI · Your Skills. Your Potential. Your Career.</span>
              <Button asChild size="sm" variant="outline">
                <Link to="/register">Create Your PathPilot Portfolio</Link>
              </Button>
            </div>
          </>
        )}
      </main>

      <PublicFooter />
    </div>
  );
}
