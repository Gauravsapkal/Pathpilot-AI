import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  CheckCircle2,
  Compass,
  ExternalLink,
  GraduationCap,
  Layers,
  Sparkles,
  Star,
} from "lucide-react";
import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { resolveWorkspaceMode } from "@/lib/workspace";
import { SearchBar } from "@/components/shared/SearchBar";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Modal } from "@/components/ui/modal";
import { Progress } from "@/components/ui/progress";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export interface CareerSkill {
  slug: string;
  name: string;
  requirement_type: string;
  target_proficiency: string;
  weight: number;
}

export interface CareerSummary {
  id: string;
  slug: string;
  title: string;
  category: string;
  description: string;
  min_education_level: string;
  experience_expectation: string;
  required_skills: CareerSkill[];
  preferred_skills: CareerSkill[];
  dataset_version: string;
}

export interface CareerDetail extends CareerSummary {
  responsibilities: string[];
  learning_resources: Array<{ title: string; url: string }>;
  project_ideas: string[];
  related_careers: Array<{ id: string; slug: string; title: string; category: string }>;
}

export interface RecommendationItem {
  id: string;
  career_id: string;
  career_slug: string;
  career_title: string;
  career_category: string;
  rank: number;
  total_score: number;
  skill_score: number;
  interest_score: number;
  education_score: number;
  matched_skills: Array<{ name: string; student_proficiency: string }>;
  missing_skills: Array<{ name: string; requirement_type: string; target_proficiency: string }>;
  explanation: string[];
  related_career_slugs: string[];
}

export interface RecommendationRun {
  id: string;
  assessment_id: string | null;
  engine_type: string;
  dataset_version: string;
  weights_config: Record<string, number>;
  created_at: string;
  items: RecommendationItem[];
}

export function CareersPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = React.useState(searchParams.get("q") ?? "");
  const [category, setCategory] = React.useState("all");
  const [selectedSlug, setSelectedSlug] = React.useState<string | null>(null);
  const [feedbackSaved, setFeedbackSaved] = React.useState<string | null>(null);

  React.useEffect(() => {
    const paramQ = searchParams.get("q") ?? "";
    if (paramQ !== query) {
      setQuery(paramQ);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const recsQuery = useQuery({
    queryKey: ["recommendations-me"],
    queryFn: () => apiRequest<RecommendationRun[]>("/recommendations/me"),
    enabled: Boolean(user?.is_verified && user.role === "student"),
  });

  const detailQuery = useQuery({
    queryKey: ["career-detail", selectedSlug],
    queryFn: () =>
      apiRequest<CareerDetail>(`/careers/${selectedSlug}`, { skipAuthRefresh: true }),
    enabled: Boolean(selectedSlug),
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

  const feedbackMutation = useMutation({
    mutationFn: (payload: { run_id: string; career_id: string; rating: number }) =>
      apiRequest("/recommendations/feedback", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_, vars) => {
      setFeedbackSaved(`Saved ${vars.rating}/5 rating for this recommendation.`);
    },
  });

  const handleQueryChange = (value: string) => {
    setQuery(value);
    if (value.trim()) {
      setSearchParams({ q: value });
    } else {
      setSearchParams({});
    }
  };

  const careers = careersQuery.data?.data ?? [];
  const latestRun = recsQuery.data?.data[0] ?? null;
  const recBySlug = React.useMemo(() => {
    const map = new Map<string, RecommendationItem>();
    for (const item of latestRun?.items ?? []) {
      map.set(item.career_slug, item);
    }
    return map;
  }, [latestRun]);

  const filtered = careers
    .filter((career) => {
      const matchesCat = category === "all" || career.category === category;
      const q = query.trim().toLowerCase();
      const matchesText =
        !q ||
        career.title.toLowerCase().includes(q) ||
        career.description.toLowerCase().includes(q) ||
        career.required_skills.some((s) => s.name.toLowerCase().includes(q));
      return matchesCat && matchesText;
    })
    .sort((a, b) => {
      const ra = recBySlug.get(a.slug);
      const rb = recBySlug.get(b.slug);
      if (ra && rb) return ra.rank - rb.rank;
      return a.title.localeCompare(b.title);
    });

  const selectedRec = selectedSlug ? recBySlug.get(selectedSlug) : undefined;
  const mode = resolveWorkspaceMode(user?.role);

  return (
    <AppShell title="Career Exploration & Recommendations" mode={mode}>
      <div className="flex flex-col gap-3 rounded-2xl border border-indigo-200/70 bg-indigo-50/60 p-4 dark:border-indigo-400/25 dark:bg-indigo-500/15 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="default">12 Curated Careers · v1.0</Badge>
            {user?.role === "student" && latestRun ? (
              <Badge variant="success">
                Weighted Scoring: 50% Skills · 30% Interests · 20% Education
              </Badge>
            ) : null}
          </div>
          <p className="text-xs text-muted-foreground">
            {user?.role === "tpo"
              ? "Reference career taxonomy used to match campus drives with qualified students."
              : user?.is_verified
                ? "Generate personalized, deterministic recommendations from your profile skills and assessment scores."
                : "Browse all 12 career paths publicly. Sign in with a verified student account to generate personalized match scores."}
          </p>
        </div>

        {user?.role === "tpo" ? (
          <Button asChild variant="accent" size="sm">
            <Link to="/tpo">Back to TPO Portal</Link>
          </Button>
        ) : user?.is_verified ? (
          <Button
            type="button"
            variant="accent"
            disabled={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {generateMutation.isPending ? "Calculating..." : "Generate Recommendations"}
          </Button>
        ) : (
          <Button asChild variant="accent" size="sm">
            <Link to="/login">Sign In for Match Scores</Link>
          </Button>
        )}
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs
          value={category}
          onValueChange={setCategory}
          items={[
            { id: "all", label: "All Tracks", count: careers.length },
            {
              id: "software",
              label: "Software",
              count: careers.filter((c) => c.category === "software").length,
            },
            {
              id: "data_ai",
              label: "Data & AI",
              count: careers.filter((c) => c.category === "data_ai").length,
            },
            {
              id: "security_cloud",
              label: "Security & Cloud",
              count: careers.filter((c) => c.category === "security_cloud").length,
            },
          ]}
        />

        <SearchBar
          value={query}
          onChange={handleQueryChange}
          placeholder="Filter by role or skill (e.g., Python, SQL)..."
          ariaLabel="Filter careers"
          className="lg:max-w-xs"
        />
      </div>

      {careersQuery.isPending ? (
        <LoadingState rows={4} />
      ) : careersQuery.isError ? (
        <ErrorState
          description={
            careersQuery.error instanceof ApiError
              ? careersQuery.error.message
              : "Could not load career catalog."
          }
          onRetry={() => void careersQuery.refetch()}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<Compass className="h-6 w-6" aria-hidden="true" />}
          title="No matching career tracks"
          description={`No careers matched "${query}". Try clearing filters or searching another skill.`}
          actionLabel="Reset Filters"
          onAction={() => {
            handleQueryChange("");
            setCategory("all");
          }}
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((career) => {
            const rec = recBySlug.get(career.slug);
            return (
              <Card
                key={career.id}
                className="flex flex-col justify-between hover:border-indigo-200"
              >
                <CardHeader>
                  <div className="flex items-center justify-between gap-2">
                    {rec ? (
                      <Badge variant="success">
                        #{rec.rank} · {rec.total_score}% Match
                      </Badge>
                    ) : (
                      <Badge variant="secondary">{career.min_education_level}</Badge>
                    )}
                    <span className="text-xs font-medium text-muted-foreground">
                      {career.required_skills.length} core skills
                    </span>
                  </div>
                  <CardTitle className="pt-1 text-lg">{career.title}</CardTitle>
                  <CardDescription className="leading-relaxed">
                    {career.description}
                  </CardDescription>
                </CardHeader>

                <CardContent className="space-y-4">
                  {rec ? (
                    <div className="space-y-2 rounded-xl border border-border bg-muted/30 p-3">
                      <div className="flex items-center justify-between text-xs">
                        <span className="text-muted-foreground">Overall Weighted Fit</span>
                        <span className="font-semibold text-indigo-700 dark:text-cyan-300">{rec.total_score}%</span>
                      </div>
                      <Progress value={rec.total_score} label={`${career.title} match`} />
                      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 pt-1 text-[11px] text-muted-foreground">
                        <span>Skills: {rec.skill_score}%</span>
                        <span>Interest: {rec.interest_score}%</span>
                        <span>Edu: {rec.education_score}%</span>
                      </div>
                    </div>
                  ) : null}

                  <div className="flex flex-wrap gap-1.5">
                    {career.required_skills.map((skill) => (
                      <Badge key={skill.slug} variant="secondary">
                        {skill.name}
                      </Badge>
                    ))}
                  </div>
                </CardContent>

                <CardFooter className="justify-between gap-2 border-t border-border/70 pt-4">
                  <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                    <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
                    {career.experience_expectation.split("(")[0].trim()}
                  </span>
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => {
                      setFeedbackSaved(null);
                      setSelectedSlug(career.slug);
                    }}
                  >
                    Inspect Track
                  </Button>
                </CardFooter>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={selectedSlug !== null}
        onClose={() => setSelectedSlug(null)}
        title={detailQuery.data?.data.title ?? "Career Details"}
        description={detailQuery.data?.data.description}
        footer={
          <>
            <Button type="button" variant="outline" onClick={() => setSelectedSlug(null)}>
              Close
            </Button>
            {selectedSlug ? (
              <>
                <Button asChild variant="secondary">
                  <Link to={`/skill-gaps?career=${encodeURIComponent(selectedSlug)}`}>
                    Analyze Skill Gaps
                  </Link>
                </Button>
                <Button asChild variant="accent">
                  <Link to={`/roadmap?career=${encodeURIComponent(selectedSlug)}`}>
                    Build Roadmap
                  </Link>
                </Button>
              </>
            ) : null}
          </>
        }
      >
        {detailQuery.isPending ? (
          <LoadingState rows={3} />
        ) : detailQuery.data ? (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">Min Education: {detailQuery.data.data.min_education_level}</Badge>
              <Badge variant="purple">{detailQuery.data.data.experience_expectation}</Badge>
            </div>

            {selectedRec ? (
              <div className="space-y-2 rounded-xl border border-indigo-200/70 bg-indigo-50/60 p-3.5 dark:border-indigo-400/25 dark:bg-indigo-500/15">
                <p className="font-semibold text-indigo-950 dark:text-indigo-100">
                  Explainable Match Breakdown ({selectedRec.total_score}%)
                </p>
                <ul className="space-y-1 text-xs text-indigo-900 dark:text-indigo-200">
                  {selectedRec.explanation.map((line) => (
                    <li key={line}>• {line}</li>
                  ))}
                </ul>
                {selectedRec.missing_skills.length > 0 ? (
                  <p className="pt-1 text-xs text-amber-900 dark:text-amber-200">
                    <strong>Missing Skills:</strong>{" "}
                    {selectedRec.missing_skills.map((m) => m.name).join(", ")}
                  </p>
                ) : null}

                {latestRun ? (
                  <div className="flex flex-wrap items-center gap-2 border-t border-indigo-200/70 pt-2 dark:border-indigo-400/25">
                    <span className="text-xs font-medium text-indigo-950 dark:text-indigo-100">Rate this match:</span>
                    {[1, 2, 3, 4, 5].map((rating) => (
                      <button
                        key={rating}
                        type="button"
                        aria-label={`Rate ${rating} out of 5`}
                        onClick={() =>
                          feedbackMutation.mutate({
                            run_id: latestRun.id,
                            career_id: selectedRec.career_id,
                            rating,
                          })
                        }
                        className="inline-flex items-center gap-0.5 rounded-lg border border-indigo-200 bg-white px-2 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-400/30 dark:bg-slate-900/70 dark:text-cyan-300 dark:hover:bg-indigo-500/25"
                      >
                        <Star className="h-3 w-3" aria-hidden="true" />
                        {rating}
                      </button>
                    ))}
                    {feedbackSaved ? (
                      <span className="text-xs font-medium text-emerald-700">{feedbackSaved}</span>
                    ) : null}
                  </div>
                ) : null}
              </div>
            ) : null}

            <div>
              <h3 className="font-semibold text-foreground">Core Responsibilities</h3>
              <ul className="mt-2 space-y-1.5 text-muted-foreground">
                {detailQuery.data.data.responsibilities.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="flex items-center gap-1.5 font-semibold text-foreground">
                <Layers className="h-4 w-4 text-purple-600" />
                Required &amp; Preferred Skills
              </h3>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {detailQuery.data.data.required_skills.map((s) => (
                  <Badge key={s.slug} variant="default">
                    Required: {s.name} ({s.target_proficiency})
                  </Badge>
                ))}
                {detailQuery.data.data.preferred_skills.map((s) => (
                  <Badge key={s.slug} variant="secondary">
                    Preferred: {s.name}
                  </Badge>
                ))}
              </div>
            </div>

            {detailQuery.data.data.learning_resources.length > 0 ? (
              <div>
                <h3 className="flex items-center gap-1.5 font-semibold text-foreground">
                  <BookOpen className="h-4 w-4 text-indigo-600" />
                  Learning Resources
                </h3>
                <ul className="mt-2 space-y-1">
                  {detailQuery.data.data.learning_resources.map((res) => (
                    <li key={res.url}>
                      <a
                        href={res.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-xs font-medium text-indigo-700 hover:underline"
                      >
                        {res.title}
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            {detailQuery.data.data.related_careers.length > 0 ? (
              <div>
                <h3 className="font-semibold text-foreground">Related Careers</h3>
                <div className="mt-2 flex flex-wrap gap-2">
                  {detailQuery.data.data.related_careers.map((rel) => (
                    <Button
                      key={rel.slug}
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setSelectedSlug(rel.slug)}
                    >
                      {rel.title}
                    </Button>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </Modal>
    </AppShell>
  );
}
