import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Clock,
  ExternalLink,
  FolderGit2,
  Github,
  Layers,
  Plus,
  Rocket,
  Trash2,
} from "lucide-react";
import * as React from "react";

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
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { type CareerSummary } from "@/pages/CareersPage";

type ProjectStatus = "saved" | "in_progress" | "completed";

interface RecommendedProject {
  id: string;
  slug: string;
  career_id: string;
  career_slug: string;
  career_title: string;
  title: string;
  problem_statement: string;
  description: string;
  technologies: string[];
  difficulty: "beginner" | "intermediate" | "advanced";
  estimated_hours: number;
  milestones: string[];
  resources: Array<{ title: string; url: string }>;
  relevance_score: number;
  matched_skills: string[];
  gap_skills_covered: string[];
  recommendation_reason: string;
  is_started: boolean;
  student_project_id: string | null;
}

interface StudentProject {
  id: string;
  project_id: string | null;
  title: string;
  status: ProjectStatus;
  github_url: string | null;
  evidence_storage_key: string | null;
  catalog_milestones: string[];
  completed_milestones: string[];
  completion_pct: number;
  notes: string | null;
  is_portfolio_visible: boolean;
  career_title: string | null;
  technologies: string[];
  updated_at: string;
}

export function ProjectsPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = React.useState("recommended");
  const [careerSlug, setCareerSlug] = React.useState("");
  const [difficulty, setDifficulty] = React.useState("");

  const [customTitle, setCustomTitle] = React.useState("");
  const [customGithub, setCustomGithub] = React.useState("");
  const [draftUrls, setDraftUrls] = React.useState<Record<string, string>>({});
  const [ghUsername, setGhUsername] = React.useState("");
  const [ghRepos, setGhRepos] = React.useState<
    Array<{
      id: number;
      name: string;
      full_name: string;
      description: string;
      html_url: string;
      language: string | null;
      stargazers_count: number;
      already_imported: boolean;
    }>
  >([]);
  const [selectedRepoUrls, setSelectedRepoUrls] = React.useState<string[]>([]);
  const [ghStatusMsg, setGhStatusMsg] = React.useState<string | null>(null);

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const recommendedQuery = useQuery({
    queryKey: ["projects-recommended", careerSlug, difficulty],
    queryFn: () => {
      const params = new URLSearchParams();
      if (careerSlug) params.set("career_id", careerSlug);
      if (difficulty) params.set("difficulty", difficulty);
      const qs = params.toString();
      return apiRequest<RecommendedProject[]>(`/projects/recommended${qs ? `?${qs}` : ""}`);
    },
  });

  const studentProjectsQuery = useQuery({
    queryKey: ["projects-student"],
    queryFn: () => apiRequest<StudentProject[]>("/projects/student"),
  });

  const createProjectMutation = useMutation({
    mutationFn: (payload: {
      project_id?: string;
      title?: string;
      status: ProjectStatus;
      github_url?: string;
      is_portfolio_visible?: boolean;
    }) =>
      apiRequest<StudentProject>("/projects/student", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      setCustomTitle("");
      setCustomGithub("");
      void queryClient.invalidateQueries({ queryKey: ["projects-recommended"] });
      void queryClient.invalidateQueries({ queryKey: ["projects-student"] });
      void queryClient.invalidateQueries({ queryKey: ["progress-me"] });
      setTab("portfolio");
    },
  });

  const updateProjectMutation = useMutation({
    mutationFn: ({
      id,
      patch,
    }: {
      id: string;
      patch: {
        status?: ProjectStatus;
        github_url?: string;
        completed_milestones?: string[];
        is_portfolio_visible?: boolean;
      };
    }) =>
      apiRequest<StudentProject>(`/projects/student/${id}`, {
        method: "PATCH",
        body: JSON.stringify(patch),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["projects-student"] });
      void queryClient.invalidateQueries({ queryKey: ["progress-me"] });
    },
  });

  const deleteProjectMutation = useMutation({
    mutationFn: (id: string) => apiRequest<void>(`/projects/student/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["projects-recommended"] });
      void queryClient.invalidateQueries({ queryKey: ["projects-student"] });
      void queryClient.invalidateQueries({ queryKey: ["progress-me"] });
    },
  });

  const fetchGithubMutation = useMutation({
    mutationFn: () => {
      const qs = ghUsername.trim() ? `?username=${encodeURIComponent(ghUsername.trim())}` : "";
      return apiRequest<
        Array<{
          id: number;
          name: string;
          full_name: string;
          description: string;
          html_url: string;
          language: string | null;
          stargazers_count: number;
          already_imported: boolean;
        }>
      >(`/projects/github-repos${qs}`);
    },
    onSuccess: (res) => {
      setGhRepos(res.data);
      setSelectedRepoUrls([]);
      setGhStatusMsg(
        res.data.length === 0 ? "No repositories found for that account." : null
      );
    },
    onError: (err) => {
      setGhStatusMsg(err instanceof ApiError ? err.message : "Could not fetch GitHub repos.");
    },
  });

  const importGithubMutation = useMutation({
    mutationFn: () => {
      const chosen = ghRepos.filter((r) => selectedRepoUrls.includes(r.html_url));
      return apiRequest<StudentProject[]>("/projects/import-github", {
        method: "POST",
        body: JSON.stringify({
          repos: chosen.map((r) => ({
            name: r.name,
            html_url: r.html_url,
            description: r.description || null,
            language: r.language || null,
          })),
        }),
      });
    },
    onSuccess: (res) => {
      setGhRepos((prev) =>
        prev.map((r) =>
          selectedRepoUrls.includes(r.html_url) ? { ...r, already_imported: true } : r
        )
      );
      setSelectedRepoUrls([]);
      setGhStatusMsg(`Imported ${res.data.length} GitHub project(s) into your public portfolio.`);
      void queryClient.invalidateQueries({ queryKey: ["projects-student"] });
    },
  });

  const careers = careersQuery.data?.data ?? [];
  const recommended = recommendedQuery.data?.data ?? [];
  const studentProjects = studentProjectsQuery.data?.data ?? [];

  return (
    <AppShell title="Projects & Portfolio" mode="student">
      <Tabs
        value={tab}
        onValueChange={setTab}
        items={[
          { id: "recommended", label: "Recommended Projects", count: recommended.length },
          { id: "portfolio", label: "My Portfolio Tracker", count: studentProjects.length },
        ]}
      />

      {tab === "recommended" ? (
        <div className="space-y-4">
          <Card>
            <CardContent className="grid gap-4 pt-5 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="proj-career-filter">Filter by target career</Label>
                <Select
                  id="proj-career-filter"
                  value={careerSlug}
                  onChange={(e) => setCareerSlug(e.target.value)}
                >
                  <option value="">Personalized (Profile & Goal Match)</option>
                  {careers.map((c) => (
                    <option key={c.slug} value={c.slug}>
                      {c.title}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="proj-diff-filter">Difficulty</Label>
                <Select
                  id="proj-diff-filter"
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

          {recommendedQuery.isPending ? (
            <LoadingState rows={4} />
          ) : recommendedQuery.isError ? (
            <ErrorState
              description={
                recommendedQuery.error instanceof ApiError
                  ? recommendedQuery.error.message
                  : "Could not load recommended projects."
              }
              onRetry={() => void recommendedQuery.refetch()}
            />
          ) : recommended.length === 0 ? (
            <EmptyState
              icon={<Layers className="h-6 w-6" aria-hidden="true" />}
              title="No curated projects match those filters"
              description="Clear the career or difficulty filter to explore all projects."
              actionLabel="Show All Projects"
              onAction={() => {
                setCareerSlug("");
                setDifficulty("");
              }}
            />
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              {recommended.map((proj) => (
                <Card key={proj.id} className="flex flex-col justify-between">
                  <CardHeader className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge variant="purple">{proj.career_title}</Badge>
                        <Badge variant="secondary" className="capitalize">
                          {proj.difficulty}
                        </Badge>
                        <Badge variant="outline" className="gap-1">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {proj.estimated_hours} hrs
                        </Badge>
                      </div>
                      <Badge variant="success">{proj.relevance_score}% Fit</Badge>
                    </div>
                    <CardTitle className="text-lg">{proj.title}</CardTitle>
                    <CardDescription>{proj.problem_statement}</CardDescription>
                  </CardHeader>

                  <CardContent className="space-y-3">
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {proj.description}
                    </p>
                    <p className="rounded-lg border border-indigo-200/70 bg-indigo-50/50 px-3 py-2 text-xs text-indigo-950 dark:border-indigo-400/25 dark:bg-indigo-500/15 dark:text-indigo-100">
                      <strong>Why Recommended:</strong> {proj.recommendation_reason}
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {proj.technologies.map((tech) => (
                        <Badge
                          key={tech}
                          variant={proj.gap_skills_covered.includes(tech) ? "warning" : "outline"}
                        >
                          {tech}
                        </Badge>
                      ))}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                      {proj.resources[0] ? (
                        <a
                          href={proj.resources[0].url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-xs font-medium text-indigo-700 hover:underline"
                        >
                          {proj.resources[0].title}
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      ) : (
                        <span />
                      )}

                      <Button
                        type="button"
                        size="sm"
                        variant={proj.is_started ? "secondary" : "accent"}
                        disabled={createProjectMutation.isPending}
                        onClick={() => {
                          if (proj.is_started) {
                            setTab("portfolio");
                          } else {
                            createProjectMutation.mutate({
                              project_id: proj.id,
                              status: "in_progress",
                            });
                          }
                        }}
                      >
                        <Rocket className="h-3.5 w-3.5" aria-hidden="true" />
                        {proj.is_started ? "View in Portfolio" : "Start Project"}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Add Custom Portfolio Project</CardTitle>
              <CardDescription>
                Track personal or coursework builds alongside recommended PathPilot projects.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (customTitle.trim().length >= 2) {
                    createProjectMutation.mutate({
                      title: customTitle.trim(),
                      status: "in_progress",
                      github_url: customGithub.trim() || undefined,
                      is_portfolio_visible: true,
                    });
                  }
                }}
                className="grid gap-3 sm:grid-cols-12 sm:items-end"
              >
                <div className="space-y-1 sm:col-span-5">
                  <Label htmlFor="custom-proj-title">Project title</Label>
                  <Input
                    id="custom-proj-title"
                    required
                    minLength={2}
                    placeholder="e.g., Campus Expense Analyzer"
                    value={customTitle}
                    onChange={(e) => setCustomTitle(e.target.value)}
                  />
                </div>
                <div className="space-y-1 sm:col-span-5">
                  <Label htmlFor="custom-proj-github">GitHub URL (optional)</Label>
                  <Input
                    id="custom-proj-github"
                    type="url"
                    placeholder="https://github.com/username/repo"
                    value={customGithub}
                    onChange={(e) => setCustomGithub(e.target.value)}
                  />
                </div>
                <div className="sm:col-span-2">
                  <Button
                    type="submit"
                    variant="accent"
                    className="w-full"
                    disabled={createProjectMutation.isPending}
                  >
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    Add
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Github className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Import Repositories from GitHub
              </CardTitle>
              <CardDescription>
                Fetch from your connected GitHub account or enter any public GitHub username to
                auto-populate portfolio projects.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-col gap-2 sm:flex-row">
                <Input
                  aria-label="GitHub username"
                  placeholder="Public GitHub username (optional if GitHub OAuth linked)"
                  value={ghUsername}
                  onChange={(e) => setGhUsername(e.target.value)}
                />
                <Button
                  type="button"
                  variant="outline"
                  disabled={fetchGithubMutation.isPending}
                  onClick={() => fetchGithubMutation.mutate()}
                >
                  <Github className="h-4 w-4" aria-hidden="true" />
                  {fetchGithubMutation.isPending ? "Loading..." : "Fetch GitHub Repos"}
                </Button>
              </div>
              {ghStatusMsg ? (
                <p className="text-xs font-medium text-indigo-700 dark:text-cyan-300">
                  {ghStatusMsg}
                </p>
              ) : null}
              {ghRepos.length > 0 ? (
                <div className="space-y-2">
                  <div className="max-h-60 space-y-1.5 overflow-y-auto pr-1">
                    {ghRepos.map((repo) => (
                      <label
                        key={repo.id}
                        className="flex cursor-pointer items-center justify-between gap-2 rounded-xl border border-border px-3 py-2 text-xs hover:bg-muted/30"
                      >
                        <div className="flex items-center gap-2.5">
                          <Checkbox
                            disabled={repo.already_imported}
                            checked={
                              repo.already_imported || selectedRepoUrls.includes(repo.html_url)
                            }
                            onChange={(e) =>
                              setSelectedRepoUrls((prev) =>
                                e.target.checked
                                  ? [...prev, repo.html_url]
                                  : prev.filter((u) => u !== repo.html_url)
                              )
                            }
                          />
                          <div>
                            <span className="font-semibold text-foreground">{repo.name}</span>
                            {repo.language ? (
                              <span className="ml-2 text-muted-foreground">({repo.language})</span>
                            ) : null}
                            {repo.description ? (
                              <p className="text-muted-foreground">{repo.description}</p>
                            ) : null}
                          </div>
                        </div>
                        {repo.already_imported ? (
                          <Badge variant="success">Imported</Badge>
                        ) : (
                          <Badge variant="outline">★ {repo.stargazers_count}</Badge>
                        )}
                      </label>
                    ))}
                  </div>
                  <Button
                    type="button"
                    variant="accent"
                    size="sm"
                    disabled={selectedRepoUrls.length === 0 || importGithubMutation.isPending}
                    onClick={() => importGithubMutation.mutate()}
                  >
                    {importGithubMutation.isPending
                      ? "Importing..."
                      : `Import Selected (${selectedRepoUrls.length})`}
                  </Button>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {studentProjectsQuery.isPending ? (
            <LoadingState rows={3} />
          ) : studentProjects.length === 0 ? (
            <EmptyState
              icon={<FolderGit2 className="h-6 w-6" aria-hidden="true" />}
              title="No portfolio projects started yet"
              description="Start a recommended project or add your own custom build above."
              actionLabel="Browse Recommended Projects"
              onAction={() => setTab("recommended")}
            />
          ) : (
            <div className="space-y-4">
              {studentProjects.map((sp) => {
                const draftUrl = draftUrls[sp.id] ?? sp.github_url ?? "";
                return (
                  <Card key={sp.id}>
                    <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant={sp.status === "completed" ? "success" : "default"}>
                            {sp.status === "completed"
                              ? "Completed"
                              : sp.status === "in_progress"
                                ? "In Progress"
                                : "Saved"}
                          </Badge>
                          {sp.career_title ? (
                            <Badge variant="purple">{sp.career_title}</Badge>
                          ) : null}
                          {sp.is_portfolio_visible ? (
                            <Badge variant="outline">Portfolio Visible</Badge>
                          ) : null}
                        </div>
                        <CardTitle className="text-lg">{sp.title}</CardTitle>
                      </div>

                      <div className="flex items-center gap-2">
                        <Select
                          aria-label={`Project status for ${sp.title}`}
                          value={sp.status}
                          disabled={updateProjectMutation.isPending}
                          onChange={(e) =>
                            updateProjectMutation.mutate({
                              id: sp.id,
                              patch: { status: e.target.value as ProjectStatus },
                            })
                          }
                          className="w-36"
                        >
                          <option value="saved">Saved</option>
                          <option value="in_progress">In Progress</option>
                          <option value="completed">Completed</option>
                        </Select>
                        <Button
                          type="button"
                          size="icon"
                          variant="ghost"
                          aria-label={`Delete project ${sp.title}`}
                          onClick={() => deleteProjectMutation.mutate(sp.id)}
                        >
                          <Trash2 className="h-4 w-4 text-rose-600" aria-hidden="true" />
                        </Button>
                      </div>
                    </CardHeader>

                    <CardContent className="space-y-4">
                      <Progress value={sp.completion_pct} label={`${sp.title} completion`} />

                      {sp.catalog_milestones.length > 0 ? (
                        <div className="space-y-2">
                          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                            Project Milestones
                          </p>
                          {sp.catalog_milestones.map((ms) => {
                            const checked = sp.completed_milestones.includes(ms);
                            return (
                              <label
                                key={ms}
                                className="flex cursor-pointer items-center gap-2.5 text-sm"
                              >
                                <Checkbox
                                  checked={checked}
                                  disabled={updateProjectMutation.isPending}
                                  onChange={(e) => {
                                    const next = e.target.checked
                                      ? [...sp.completed_milestones, ms]
                                      : sp.completed_milestones.filter((m) => m !== ms);
                                    updateProjectMutation.mutate({
                                      id: sp.id,
                                      patch: { completed_milestones: next },
                                    });
                                  }}
                                />
                                <span
                                  className={
                                    checked ? "text-muted-foreground line-through" : "text-foreground"
                                  }
                                >
                                  {ms}
                                </span>
                                {checked ? (
                                  <CheckCircle2
                                    className="h-4 w-4 text-emerald-600"
                                    aria-hidden="true"
                                  />
                                ) : null}
                              </label>
                            );
                          })}
                        </div>
                      ) : null}

                      <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                        <div className="flex-1 space-y-1">
                          <Label htmlFor={`gh-${sp.id}`}>GitHub repository URL</Label>
                          <Input
                            id={`gh-${sp.id}`}
                            placeholder="https://github.com/username/project"
                            value={draftUrl}
                            onChange={(e) =>
                              setDraftUrls((prev) => ({ ...prev, [sp.id]: e.target.value }))
                            }
                          />
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          disabled={updateProjectMutation.isPending}
                          onClick={() =>
                            updateProjectMutation.mutate({
                              id: sp.id,
                              patch: {
                                github_url: draftUrl.trim(),
                                is_portfolio_visible: true,
                              },
                            })
                          }
                        >
                          Save Repository Link
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
