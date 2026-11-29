import { Bookmark, BookmarkCheck, Briefcase, ExternalLink, MapPin } from "lucide-react";
import * as React from "react";

import { AppShell } from "@/components/shared/AppShell";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { SearchBar } from "@/components/shared/SearchBar";
import { EmptyState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/modal";
import { Tabs } from "@/components/ui/tabs";
import { DEMO_JOBS, type DemoJob } from "@/data/demoData";

export function JobsPage() {
  const [query, setQuery] = React.useState("");
  const [workMode, setWorkMode] = React.useState("all");
  const [savedIds, setSavedIds] = React.useState<string[]>(["demo-job-1"]);
  const [selectedJob, setSelectedJob] = React.useState<DemoJob | null>(null);

  const toggleSave = (id: string) => {
    setSavedIds((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  const filtered = DEMO_JOBS.filter((job) => {
    const matchesMode =
      workMode === "all" ||
      (workMode === "saved" ? savedIds.includes(job.id) : job.remoteType === workMode);
    const q = query.trim().toLowerCase();
    const matchesText =
      !q ||
      job.title.toLowerCase().includes(q) ||
      job.company.toLowerCase().includes(q) ||
      job.location.toLowerCase().includes(q) ||
      job.skills.some((s) => s.toLowerCase().includes(q));
    return matchesMode && matchesText;
  });

  return (
    <AppShell title="Job Discovery" mode="student">
      <DemoBanner
        title="Job Discovery Shell (Demo Samples)"
        description="These cards demonstrate filter controls, attribution badges, and save/apply layout. Real provider feeds (Himalayas, Greenhouse, Lever, Adzuna) connect via Celery sync in Phase 7."
      />

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs
          value={workMode}
          onValueChange={setWorkMode}
          items={[
            { id: "all", label: "All Samples", count: DEMO_JOBS.length },
            { id: "remote", label: "Remote" },
            { id: "hybrid", label: "Hybrid" },
            { id: "onsite", label: "Onsite" },
            { id: "saved", label: "Saved", count: savedIds.length },
          ]}
        />

        <SearchBar
          value={query}
          onChange={setQuery}
          placeholder="Search role, location, or skill..."
          ariaLabel="Search sample jobs"
          className="lg:max-w-xs"
        />
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          icon={<Briefcase className="h-6 w-6" aria-hidden="true" />}
          title="No sample listings match those filters"
          description="Adjust your work mode filter or search keyword to view available job shell cards."
          actionLabel="Show All Sample Jobs"
          onAction={() => {
            setQuery("");
            setWorkMode("all");
          }}
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((job) => {
            const isSaved = savedIds.includes(job.id);
            return (
              <Card key={job.id} className="hover:border-indigo-200">
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="demo">Demo Listing</Badge>
                      <Badge variant="default">{job.remoteType.toUpperCase()}</Badge>
                      <Badge variant="secondary">{job.experienceLevel}</Badge>
                      <span className="text-xs text-muted-foreground">{job.postedLabel}</span>
                    </div>
                    <CardTitle className="text-lg">{job.title}</CardTitle>
                    <CardDescription className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="font-medium text-foreground">{job.company}</span>
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                        {job.location}
                      </span>
                      <span>{job.compensation}</span>
                    </CardDescription>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="success">{job.matchPreview}% Preview Match</Badge>
                    <Button
                      type="button"
                      variant={isSaved ? "secondary" : "outline"}
                      size="sm"
                      onClick={() => toggleSave(job.id)}
                    >
                      {isSaved ? (
                        <>
                          <BookmarkCheck className="h-4 w-4 text-indigo-700" aria-hidden="true" />
                          Saved
                        </>
                      ) : (
                        <>
                          <Bookmark className="h-4 w-4" aria-hidden="true" />
                          Save
                        </>
                      )}
                    </Button>
                    <Button type="button" size="sm" onClick={() => setSelectedJob(job)}>
                      View Details
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="flex flex-col gap-3 border-t border-border/70 pt-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex flex-wrap gap-1.5">
                    {job.skills.map((skill) => (
                      <Badge key={skill} variant="outline">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                  <span className="text-xs text-muted-foreground">
                    Source: {job.sourceAttribution}
                  </span>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={selectedJob !== null}
        onClose={() => setSelectedJob(null)}
        title={selectedJob?.title ?? ""}
        description={
          selectedJob ? `${selectedJob.company} · ${selectedJob.location}` : undefined
        }
        footer={
          <Button type="button" variant="outline" onClick={() => setSelectedJob(null)}>
            Close
          </Button>
        }
      >
        {selectedJob ? (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <Badge variant="demo">Demo Preview Only</Badge>
              <Badge variant="default">{selectedJob.compensation}</Badge>
              <Badge variant="secondary">{selectedJob.sourceAttribution}</Badge>
            </div>
            <p className="leading-relaxed text-muted-foreground">{selectedJob.description}</p>
            <div className="rounded-xl border border-border bg-muted/40 p-3.5 text-xs text-muted-foreground">
              <p className="flex items-center gap-1.5 font-semibold text-foreground">
                <ExternalLink className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
                Original Apply URL Policy
              </p>
              <p className="mt-1">
                In Phase 7, clicking Apply Now opens the verified employer or provider URL directly
                and never fakes an automated submission.
              </p>
            </div>
          </div>
        ) : null}
      </Modal>
    </AppShell>
  );
}
