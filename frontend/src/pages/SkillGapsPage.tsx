import { useQuery } from "@tanstack/react-query";
import { AlertCircle, Award, CheckCircle2, Compass, Layers, Sparkles } from "lucide-react";
import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { SkillVerificationModal } from "@/components/skills/SkillVerificationModal";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError, apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";
import { type CareerSummary } from "@/pages/CareersPage";

interface SkillGapItem {
  skill_slug: string;
  skill_name: string;
  requirement_type: string;
  student_proficiency: string | null;
  recommended_proficiency: string;
  status: "matched" | "developing" | "missing";
  priority: "high" | "medium" | "low" | "maintained";
}

interface CareerSkillGapSummary {
  career_id: string;
  career_slug: string;
  career_title: string;
  readiness_pct: number;
  matched_count: number;
  developing_count: number;
  missing_count: number;
  all_items: SkillGapItem[];
}

interface SkillGapPayload {
  careers: CareerSkillGapSummary[];
  shared_missing_skills: string[];
  student_skill_count: number;
}

interface SkillQuizOverview {
  skill_slug: string;
  skill_name: string;
  is_verified: boolean;
  best_score_pct: number | null;
}

export function SkillGapsPage() {
  const [searchParams] = useSearchParams();
  const initialSlug = searchParams.get("career");

  const [selectedSlugs, setSelectedSlugs] = React.useState<string[]>(
    initialSlug ? [initialSlug] : ["data-analyst", "python-developer"]
  );
  const [limitNotice, setLimitNotice] = React.useState<string | null>(null);
  const [quizSkillSlug, setQuizSkillSlug] = React.useState<string | null>(null);

  const careersQuery = useQuery({
    queryKey: ["careers-catalog"],
    queryFn: () => apiRequest<CareerSummary[]>("/careers?page_size=50", { skipAuthRefresh: true }),
  });

  const quizzesQuery = useQuery({
    queryKey: ["skills-quizzes"],
    queryFn: () => apiRequest<SkillQuizOverview[]>("/skills/quizzes"),
  });

  const gapsQuery = useQuery({
    queryKey: ["skill-gaps", selectedSlugs.join(",")],
    queryFn: () =>
      apiRequest<SkillGapPayload>(
        `/skill-gaps?career_ids=${encodeURIComponent(selectedSlugs.join(","))}`
      ),
    enabled: selectedSlugs.length > 0,
  });

  const toggleCareer = (slug: string) => {
    setLimitNotice(null);
    setSelectedSlugs((prev) => {
      if (prev.includes(slug)) {
        return prev.length > 1 ? prev.filter((s) => s !== slug) : prev;
      }
      if (prev.length >= 3) {
        setLimitNotice("You can compare up to 3 careers side by side.");
        return prev;
      }
      return [...prev, slug];
    });
  };

  const allCareers = careersQuery.data?.data ?? [];
  const analysis = gapsQuery.data?.data;
  const quizStatusBySlug = React.useMemo(() => {
    const map = new Map<string, SkillQuizOverview>();
    for (const q of quizzesQuery.data?.data ?? []) {
      map.set(q.skill_slug, q);
    }
    return map;
  }, [quizzesQuery.data]);

  return (
    <AppShell title="Skill Gap Analysis" mode="student">
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Compare Careers Against Your Skills</CardTitle>
              <CardDescription>
                Select 1 to 3 careers to inspect matched, developing, and missing skills with
                learning priorities.
              </CardDescription>
            </div>
            <Button asChild variant="outline" size="sm">
              <Link to="/profile">Update My Skills</Link>
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {allCareers.map((c) => {
              const active = selectedSlugs.includes(c.slug);
              return (
                <button
                  key={c.slug}
                  type="button"
                  aria-pressed={active}
                  onClick={() => toggleCareer(c.slug)}
                  className={cn(
                    "rounded-full border px-3 py-1.5 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active
                      ? "border-indigo-600 bg-indigo-600 text-white"
                      : "border-border bg-card text-foreground hover:bg-muted"
                  )}
                >
                  {c.title}
                </button>
              );
            })}
          </div>
          {limitNotice ? (
            <p className="text-xs font-medium text-amber-800">{limitNotice}</p>
          ) : null}
        </CardContent>
      </Card>

      {gapsQuery.isPending ? (
        <LoadingState rows={4} />
      ) : gapsQuery.isError ? (
        <ErrorState
          description={
            gapsQuery.error instanceof ApiError
              ? gapsQuery.error.message
              : "Could not compute skill gaps."
          }
          onRetry={() => void gapsQuery.refetch()}
        />
      ) : !analysis ? (
        <EmptyState
          icon={<Compass className="h-6 w-6" />}
          title="Select a career to analyze"
          description="Pick at least one career above to inspect your skill readiness."
        />
      ) : (
        <>
          {analysis.shared_missing_skills.length > 0 && analysis.careers.length > 1 ? (
            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs text-indigo-950">
              <Sparkles className="h-4 w-4 shrink-0 text-indigo-600" aria-hidden="true" />
              <span className="font-semibold">High-Leverage Shared Missing Skills:</span>
              {analysis.shared_missing_skills.map((skill) => (
                <Badge key={skill} variant="default">
                  {skill}
                </Badge>
              ))}
            </div>
          ) : null}

          <div className="space-y-6">
            {analysis.careers.map((career) => (
              <Card key={career.career_id}>
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="space-y-1">
                    <CardTitle className="font-display text-xl">{career.career_title}</CardTitle>
                    <CardDescription>
                      {career.matched_count} matched · {career.developing_count} developing ·{" "}
                      {career.missing_count} missing
                    </CardDescription>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    <div className="w-36 space-y-1">
                      <div className="flex justify-between text-xs">
                        <span className="text-muted-foreground">Readiness</span>
                        <span className="font-semibold text-indigo-700">
                          {career.readiness_pct}%
                        </span>
                      </div>
                      <Progress value={career.readiness_pct} label={career.career_title} />
                    </div>
                    <Button asChild size="sm" variant="accent">
                      <Link to={`/roadmap?career=${encodeURIComponent(career.career_slug)}`}>
                        <Layers className="h-3.5 w-3.5" aria-hidden="true" />
                        Generate Roadmap
                      </Link>
                    </Button>
                  </div>
                </CardHeader>

                <CardContent>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Skill</TableHead>
                        <TableHead>Requirement</TableHead>
                        <TableHead>Your Level</TableHead>
                        <TableHead>Target</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Priority</TableHead>
                        <TableHead className="text-right">Verification</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {career.all_items.map((item) => {
                        const quizInfo = quizStatusBySlug.get(item.skill_slug);
                        return (
                          <TableRow key={item.skill_slug}>
                            <TableCell className="font-medium">{item.skill_name}</TableCell>
                            <TableCell className="capitalize text-muted-foreground">
                              {item.requirement_type}
                            </TableCell>
                            <TableCell className="capitalize">
                              {item.student_proficiency ?? "None"}
                            </TableCell>
                            <TableCell className="capitalize">
                              {item.recommended_proficiency}
                            </TableCell>
                            <TableCell>
                              {item.status === "matched" ? (
                                <Badge variant="success">
                                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                                  Matched
                                </Badge>
                              ) : item.status === "developing" ? (
                                <Badge variant="warning">Developing</Badge>
                              ) : (
                                <Badge variant="danger">
                                  <AlertCircle className="h-3 w-3" aria-hidden="true" />
                                  Missing
                                </Badge>
                              )}
                            </TableCell>
                            <TableCell>
                              <Badge
                                variant={
                                  item.priority === "high"
                                    ? "danger"
                                    : item.priority === "medium"
                                      ? "warning"
                                      : "secondary"
                                }
                                className="capitalize"
                              >
                                {item.priority}
                              </Badge>
                            </TableCell>
                            <TableCell className="text-right">
                              {quizInfo?.is_verified ? (
                                <Badge variant="success" className="gap-1">
                                  <Award className="h-3 w-3" aria-hidden="true" />
                                  Verified
                                </Badge>
                              ) : (
                                <Button
                                  type="button"
                                  size="sm"
                                  variant="outline"
                                  onClick={() => setQuizSkillSlug(item.skill_slug)}
                                >
                                  Verify Skill
                                </Button>
                              )}
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </TableBody>
                  </Table>
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}

      <SkillVerificationModal
        skillSlug={quizSkillSlug}
        onClose={() => setQuizSkillSlug(null)}
      />
    </AppShell>
  );
}
