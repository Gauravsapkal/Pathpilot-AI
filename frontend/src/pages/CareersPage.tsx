import { CheckCircle2, Compass, GraduationCap, Layers } from "lucide-react";
import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { SearchBar } from "@/components/shared/SearchBar";
import { EmptyState } from "@/components/shared/States";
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
import { DEMO_CAREERS, type DemoCareer } from "@/data/demoData";

export function CareersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [query, setQuery] = React.useState(searchParams.get("q") ?? "");
  const [category, setCategory] = React.useState("all");
  const [selectedCareer, setSelectedCareer] = React.useState<DemoCareer | null>(null);

  React.useEffect(() => {
    const paramQ = searchParams.get("q") ?? "";
    if (paramQ !== query) {
      setQuery(paramQ);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const handleQueryChange = (value: string) => {
    setQuery(value);
    if (value.trim()) {
      setSearchParams({ q: value });
    } else {
      setSearchParams({});
    }
  };

  const filtered = DEMO_CAREERS.filter((career) => {
    const matchesCat = category === "all" || career.category === category;
    const q = query.trim().toLowerCase();
    const matchesText =
      !q ||
      career.title.toLowerCase().includes(q) ||
      career.summary.toLowerCase().includes(q) ||
      career.requiredSkills.some((s) => s.toLowerCase().includes(q));
    return matchesCat && matchesText;
  });

  return (
    <AppShell title="Career Exploration" mode="student">
      <DemoBanner
        title="Career Catalog UI Preview"
        description="Showing 6 representative career tracks with sample fit scores. The full 12-career engine connects in Phase 5."
      />

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs
          value={category}
          onValueChange={setCategory}
          items={[
            { id: "all", label: "All Tracks", count: DEMO_CAREERS.length },
            {
              id: "software",
              label: "Software",
              count: DEMO_CAREERS.filter((c) => c.category === "software").length,
            },
            {
              id: "data_ai",
              label: "Data & AI",
              count: DEMO_CAREERS.filter((c) => c.category === "data_ai").length,
            },
            {
              id: "security_cloud",
              label: "Security & Cloud",
              count: DEMO_CAREERS.filter((c) => c.category === "security_cloud").length,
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

      {filtered.length === 0 ? (
        <EmptyState
          icon={<Compass className="h-6 w-6" aria-hidden="true" />}
          title="No matching career tracks"
          description={`No preview career paths matched "${query}". Try clearing filters or searching another skill.`}
          actionLabel="Reset Filters"
          onAction={() => {
            handleQueryChange("");
            setCategory("all");
          }}
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((career) => (
            <Card key={career.id} className="flex flex-col justify-between hover:border-indigo-200">
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="demo">Demo Fit · {career.matchScore}%</Badge>
                  <span className="text-xs font-medium text-muted-foreground">
                    ~{career.roadmapMonths} mo roadmap
                  </span>
                </div>
                <CardTitle className="pt-1 text-lg">{career.title}</CardTitle>
                <CardDescription className="leading-relaxed">{career.summary}</CardDescription>
              </CardHeader>

              <CardContent className="space-y-4">
                <div>
                  <div className="mb-1.5 flex items-center justify-between text-xs">
                    <span className="text-muted-foreground">Preview Match Score</span>
                    <span className="font-semibold text-indigo-700">{career.matchScore}%</span>
                  </div>
                  <Progress value={career.matchScore} label={`${career.title} preview match`} />
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {career.requiredSkills.map((skill) => (
                    <Badge key={skill} variant="secondary">
                      {skill}
                    </Badge>
                  ))}
                </div>
              </CardContent>

              <CardFooter className="justify-between gap-2 border-t border-border/70 pt-4">
                <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
                  {career.demandLabel}
                </span>
                <Button type="button" size="sm" onClick={() => setSelectedCareer(career)}>
                  Inspect Track
                </Button>
              </CardFooter>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={selectedCareer !== null}
        onClose={() => setSelectedCareer(null)}
        title={selectedCareer?.title ?? ""}
        description={selectedCareer?.summary}
        footer={
          <>
            <Button type="button" variant="outline" onClick={() => setSelectedCareer(null)}>
              Close
            </Button>
            <Button asChild variant="accent">
              <Link to="/jobs">Find Related Jobs</Link>
            </Button>
          </>
        }
      >
        {selectedCareer ? (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="demo">Demo Career Profile</Badge>
              <Badge variant="default">{selectedCareer.entryEducation}</Badge>
              <Badge variant="purple">{selectedCareer.salaryRangeInr}</Badge>
            </div>

            <div>
              <h3 className="font-semibold text-foreground">Core Responsibilities</h3>
              <ul className="mt-2 space-y-1.5 text-muted-foreground">
                {selectedCareer.responsibilities.map((item) => (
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
                {selectedCareer.requiredSkills.map((s) => (
                  <Badge key={s} variant="default">
                    Required: {s}
                  </Badge>
                ))}
                {selectedCareer.preferredSkills.map((s) => (
                  <Badge key={s} variant="secondary">
                    Preferred: {s}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        ) : null}
      </Modal>
    </AppShell>
  );
}
