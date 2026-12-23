import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  CheckCircle2,
  Copy,
  Download,
  Plus,
  Printer,
  Sparkles,
  UserCheck,
} from "lucide-react";
import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";
import { type CareerSummary } from "@/pages/CareersPage";
import { type ResumeAnalysisItem } from "@/pages/ResumePage";

export interface TailoredResumeData {
  full_name: string;
  headline: string;
  contact_line: string;
  target_role_title: string;
  professional_summary: string;
  skill_categories: Array<{ category: string; skills: string[] }>;
  upgraded_projects: Array<{
    title: string;
    tech_stack: string[];
    bullets: string[];
    url?: string | null;
  }>;
  upgraded_experience: Array<{
    role: string;
    organization: string;
    duration: string;
    bullets: string[];
  }>;
  education: string[];
  certifications: string[];
  integrated_skills: string[];
  generation_mode: "gemini_ai" | "rules_builder";
  honesty_note: string;
}

interface Props {
  analysis: ResumeAnalysisItem | null;
  careers: CareerSummary[];
  defaultCareerSlug: string;
  initialSelectedSkills: string[];
  onSyncedToProfile?: (msg: string) => void;
}

function toPlainMarkdown(data: TailoredResumeData): string {
  const lines: string[] = [
    `# ${data.full_name}`,
    `**${data.headline}**`,
    data.contact_line,
    "",
    "## Professional Summary",
    data.professional_summary,
    "",
    "## Technical Skills",
    ...data.skill_categories.map((c) => `- **${c.category}:** ${c.skills.join(", ")}`),
    "",
  ];
  if (data.upgraded_experience.length > 0) {
    lines.push("## Experience");
    for (const ex of data.upgraded_experience) {
      lines.push(`### ${ex.role} — ${ex.organization}${ex.duration ? ` (${ex.duration})` : ""}`);
      for (const b of ex.bullets) lines.push(`- ${b}`);
      lines.push("");
    }
  }
  if (data.upgraded_projects.length > 0) {
    lines.push("## Projects");
    for (const pr of data.upgraded_projects) {
      lines.push(
        `### ${pr.title}${pr.tech_stack.length ? ` (${pr.tech_stack.join(", ")})` : ""}${pr.url ? ` — ${pr.url}` : ""}`
      );
      for (const b of pr.bullets) lines.push(`- ${b}`);
      lines.push("");
    }
  }
  if (data.education.length > 0) {
    lines.push("## Education");
    for (const ed of data.education) lines.push(`- ${ed}`);
  }
  return lines.join("\n");
}

export function ResumeBuilderStudio({
  analysis,
  careers,
  defaultCareerSlug,
  initialSelectedSkills,
  onSyncedToProfile,
}: Props) {
  const queryClient = useQueryClient();

  const [careerSlug, setCareerSlug] = React.useState(defaultCareerSlug);
  const [tone, setTone] = React.useState<"ats_technical" | "fresher_impact" | "executive">(
    "ats_technical"
  );
  const [templateStyle, setTemplateStyle] = React.useState<"classic" | "modern">("modern");

  const [selectedMissing, setSelectedMissing] = React.useState<string[]>(initialSelectedSkills);
  const [customSkillInput, setCustomSkillInput] = React.useState("");

  const af = analysis?.autofill_preview;
  const [fullName, setFullName] = React.useState(af?.full_name ?? "");
  const [email, setEmail] = React.useState(af?.detected_email ?? "");
  const [phone, setPhone] = React.useState(af?.phone ?? "");
  const [location, setLocation] = React.useState(af?.location ?? "");
  const [linkedinUrl, setLinkedinUrl] = React.useState("");
  const [githubUrl, setGithubUrl] = React.useState("");
  const [summaryOverride, setSummaryOverride] = React.useState(
    analysis?.pro_report?.professional_summary_draft ?? ""
  );

  const [tailored, setTailored] = React.useState<TailoredResumeData | null>(null);
  const [copied, setCopied] = React.useState(false);
  const [syncNotice, setSyncNotice] = React.useState<string | null>(null);

  React.useEffect(() => {
    setSelectedMissing(initialSelectedSkills);
  }, [initialSelectedSkills]);

  React.useEffect(() => {
    if (!analysis) return;
    if (analysis.autofill_preview) {
      setFullName((prev) => prev || analysis.autofill_preview?.full_name || "");
      setEmail((prev) => prev || analysis.autofill_preview?.detected_email || "");
      setPhone((prev) => prev || analysis.autofill_preview?.phone || "");
      setLocation((prev) => prev || analysis.autofill_preview?.location || "");
    }
    if (analysis.pro_report?.professional_summary_draft) {
      setSummaryOverride(analysis.pro_report.professional_summary_draft);
    }
  }, [analysis]);

  const missingCandidates = React.useMemo(() => {
    const base = analysis?.missing_keywords ?? [];
    const merged = [...base];
    for (const sk of selectedMissing) {
      if (!merged.some((m) => m.toLowerCase() === sk.toLowerCase())) {
        merged.push(sk);
      }
    }
    return merged;
  }, [analysis?.missing_keywords, selectedMissing]);

  const tailorMutation = useMutation({
    mutationFn: () =>
      apiRequest<TailoredResumeData>("/resumes/tailor", {
        method: "POST",
        body: JSON.stringify({
          analysis_id: analysis?.id ?? null,
          target_career_id: careerSlug || null,
          skills_to_integrate: selectedMissing,
          tone,
          full_name: fullName.trim() || null,
          email: email.trim() || null,
          phone: phone.trim() || null,
          location: location.trim() || null,
          linkedin_url: linkedinUrl.trim() || null,
          github_url: githubUrl.trim() || null,
          summary_override: summaryOverride.trim() || null,
        }),
      }),
    onSuccess: (res) => {
      setSyncNotice(null);
      setTailored(res.data);
    },
  });

  const syncProfileMutation = useMutation({
    mutationFn: () => {
      const skillsToSave = (tailored?.integrated_skills ?? selectedMissing).map((name) => ({
        name,
        proficiency: "beginner" as const,
      }));
      return apiRequest<{ completion_pct: number }>("/profiles/me/autofill-apply", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName.trim() || undefined,
          location: location.trim() || undefined,
          skills: skillsToSave,
          apply_basic_info: Boolean(fullName.trim() || location.trim()),
          apply_education: false,
          apply_skills: skillsToSave.length > 0,
          apply_projects: false,
          apply_experience: false,
          merge_mode: "merge",
        }),
      });
    },
    onSuccess: (res) => {
      const msg = `Synced integrated role skills cleanly to your profile (${res.data.completion_pct}% complete).`;
      setSyncNotice(msg);
      onSyncedToProfile?.(msg);
      void queryClient.invalidateQueries({ queryKey: ["student-profile"] });
      void queryClient.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });

  const toggleSkill = (skill: string) => {
    setSelectedMissing((prev) =>
      prev.includes(skill) ? prev.filter((s) => s !== skill) : [...prev, skill]
    );
  };

  const handleAddCustomSkill = () => {
    const clean = customSkillInput.trim();
    if (!clean) return;
    if (!selectedMissing.some((s) => s.toLowerCase() === clean.toLowerCase())) {
      setSelectedMissing((prev) => [...prev, clean]);
    }
    setCustomSkillInput("");
  };

  const handleCopyMarkdown = async () => {
    if (!tailored) return;
    try {
      await navigator.clipboard.writeText(toPlainMarkdown(tailored));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failure
    }
  };

  const handleDownloadMarkdown = () => {
    if (!tailored) return;
    const blob = new Blob([toPlainMarkdown(tailored)], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(tailored.full_name || "pathpilot-resume").toLowerCase().replace(/\s+/g, "-")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left Studio Controls */}
      <Card className="no-print lg:col-span-5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary" aria-hidden="true" />
            AI Resume Creator &amp; Role Tailor
          </CardTitle>
          <CardDescription>
            Select missing role skills to integrate and generate an ATS-ready, structured resume.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="rb-career">Target Role</Label>
              <Select
                id="rb-career"
                value={careerSlug}
                onChange={(e) => setCareerSlug(e.target.value)}
              >
                <option value="">General Tech Role</option>
                {careers.map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.title}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="rb-tone">Writing Tone</Label>
              <Select
                id="rb-tone"
                value={tone}
                onChange={(e) =>
                  setTone(e.target.value as "ats_technical" | "fresher_impact" | "executive")
                }
              >
                <option value="ats_technical">ATS Technical</option>
                <option value="fresher_impact">Fresher Impact</option>
                <option value="executive">Concise Executive</option>
              </Select>
            </div>
          </div>

          <div className="space-y-2 rounded-xl border border-border/80 bg-muted/30 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold text-foreground">
                Integrate Missing Role Skills ({selectedMissing.length} selected)
              </p>
              <Badge variant="outline" className="shrink-0 whitespace-nowrap">
                Honest Integration
              </Badge>
            </div>
            {missingCandidates.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {missingCandidates.map((sk) => {
                  const checked = selectedMissing.includes(sk);
                  return (
                    <label
                      key={sk}
                      className={cn(
                        "inline-flex cursor-pointer items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition",
                        checked
                          ? "border-primary/50 bg-primary/15 text-foreground"
                          : "border-border bg-card/70 text-muted-foreground hover:text-foreground"
                      )}
                    >
                      <Checkbox
                        checked={checked}
                        onChange={() => toggleSkill(sk)}
                        className="h-3.5 w-3.5"
                      />
                      <span>{sk}</span>
                    </label>
                  );
                })}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">
                Analyze a resume first or add target skills below to weave them into your resume.
              </p>
            )}
            <div className="flex gap-2 pt-1">
              <Input
                value={customSkillInput}
                onChange={(e) => setCustomSkillInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    handleAddCustomSkill();
                  }
                }}
                placeholder="Add another skill (e.g., Kubernetes)"
                className="h-8 text-xs"
              />
              <Button type="button" size="sm" variant="outline" onClick={handleAddCustomSkill}>
                <Plus className="h-3.5 w-3.5" />
                Add
              </Button>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="rb-name">Full Name</Label>
              <Input
                id="rb-name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your Full Name"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="rb-loc">Location</Label>
              <Input
                id="rb-loc"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Pune, India"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="rb-email">Email</Label>
              <Input
                id="rb-email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.edu"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="rb-phone">Phone</Label>
              <Input
                id="rb-phone"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 98..."
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="rb-li">LinkedIn URL</Label>
              <Input
                id="rb-li"
                value={linkedinUrl}
                onChange={(e) => setLinkedinUrl(e.target.value)}
                placeholder="https://linkedin.com/in/..."
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="rb-gh">GitHub URL</Label>
              <Input
                id="rb-gh"
                value={githubUrl}
                onChange={(e) => setGithubUrl(e.target.value)}
                placeholder="https://github.com/..."
              />
            </div>
          </div>

          <div className="space-y-1">
            <Label htmlFor="rb-summary">Professional Summary (optional override)</Label>
            <Textarea
              id="rb-summary"
              rows={3}
              value={summaryOverride}
              onChange={(e) => setSummaryOverride(e.target.value)}
              placeholder="Leave blank to let PathPilot AI generate a tailored summary..."
            />
          </div>

          {tailorMutation.isError ? (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200"
            >
              {tailorMutation.error instanceof ApiError
                ? tailorMutation.error.message
                : "Could not generate tailored resume."}
            </div>
          ) : null}

          <Button
            type="button"
            variant="accent"
            className="w-full"
            disabled={tailorMutation.isPending}
            onClick={() => tailorMutation.mutate()}
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {tailorMutation.isPending
              ? "Crafting Tailored Resume..."
              : "Generate Tailored ATS Resume"}
          </Button>
        </CardContent>
      </Card>

      {/* Right Live Printable ATS Resume Sheet */}
      <div className="space-y-4 lg:col-span-7">
        <div className="no-print flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-border/70 bg-card/80 px-4 py-3">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-muted-foreground">Template:</span>
            <Button
              type="button"
              size="sm"
              variant={templateStyle === "modern" ? "default" : "outline"}
              onClick={() => setTemplateStyle("modern")}
            >
              Modern Navy
            </Button>
            <Button
              type="button"
              size="sm"
              variant={templateStyle === "classic" ? "default" : "outline"}
              onClick={() => setTemplateStyle("classic")}
            >
              Classic ATS
            </Button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {tailored ? (
              <>
                <Button type="button" size="sm" variant="outline" onClick={() => void handleCopyMarkdown()}>
                  {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "Copied" : "Copy MD"}
                </Button>
                <Button type="button" size="sm" variant="outline" onClick={handleDownloadMarkdown}>
                  <Download className="h-3.5 w-3.5" />
                  Export .md
                </Button>
                <Button type="button" size="sm" variant="outline" onClick={() => window.print()}>
                  <Printer className="h-3.5 w-3.5" />
                  Print / Save PDF
                </Button>
                {tailored.integrated_skills.length > 0 ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="accent"
                    disabled={syncProfileMutation.isPending}
                    onClick={() => syncProfileMutation.mutate()}
                  >
                    <UserCheck className="h-3.5 w-3.5" />
                    {syncProfileMutation.isPending ? "Syncing..." : "Sync Skills to Profile"}
                  </Button>
                ) : null}
              </>
            ) : null}
          </div>
        </div>

        {syncNotice ? (
          <div className="no-print flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{syncNotice}</span>
          </div>
        ) : null}

        {!tailored ? (
          <Card className="no-print flex min-h-[280px] flex-col items-center justify-center p-5 text-center sm:min-h-[420px] sm:p-8">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <Sparkles className="h-6 w-6" aria-hidden="true" />
            </div>
            <h3 className="font-display text-lg font-bold text-foreground">
              Ready to Build Your Upgraded ATS Resume
            </h3>
            <p className="mt-1.5 max-w-md text-sm text-muted-foreground">
              Select the missing role skills on the left and click{" "}
              <strong>Generate Tailored ATS Resume</strong> to preview a clean, printable resume
              with upgraded project bullets.
            </p>
          </Card>
        ) : (
          <div
            id="printable-resume-sheet"
            className="rounded-2xl border border-slate-200 bg-white p-4 text-slate-900 shadow-elevated sm:p-8 lg:p-10"
          >
            <div className="no-print mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <Badge variant={tailored.generation_mode === "gemini_ai" ? "purple" : "secondary"}>
                {tailored.generation_mode === "gemini_ai"
                  ? "Tailored with Google Gemini AI"
                  : "Tailored with ATS Rules Builder"}
              </Badge>
              <span className="text-[11px] text-slate-500">{tailored.honesty_note}</span>
            </div>

            {/* Resume Header */}
            <header
              className={cn(
                "border-b pb-4",
                templateStyle === "modern" ? "border-indigo-700/80" : "border-slate-800"
              )}
            >
              <h2
                className={cn(
                  "font-display text-2xl font-bold tracking-tight",
                  templateStyle === "modern" ? "text-slate-950" : "text-black"
                )}
              >
                {tailored.full_name}
              </h2>
              <p
                className={cn(
                  "mt-0.5 text-sm font-semibold",
                  templateStyle === "modern" ? "text-indigo-700" : "text-slate-700"
                )}
              >
                {tailored.headline}
              </p>
              {tailored.contact_line ? (
                <p className="mt-1 text-xs text-slate-600">{tailored.contact_line}</p>
              ) : null}
            </header>

            <div className="mt-5 space-y-5 text-[13px] leading-relaxed">
              {/* Summary */}
              <section>
                <h3
                  className={cn(
                    "mb-1.5 border-b border-slate-200 pb-0.5 text-xs font-bold uppercase tracking-wider",
                    templateStyle === "modern" ? "text-indigo-800" : "text-slate-900"
                  )}
                >
                  Professional Summary
                </h3>
                <p className="text-slate-800">{tailored.professional_summary}</p>
              </section>

              {/* Categorized Skills */}
              {tailored.skill_categories.length > 0 ? (
                <section>
                  <h3
                    className={cn(
                      "mb-1.5 border-b border-slate-200 pb-0.5 text-xs font-bold uppercase tracking-wider",
                      templateStyle === "modern" ? "text-indigo-800" : "text-slate-900"
                    )}
                  >
                    Technical Skills
                  </h3>
                  <div className="space-y-1">
                    {tailored.skill_categories.map((cat) => (
                      <p key={cat.category} className="text-slate-800">
                        <strong className="font-semibold text-slate-950">{cat.category}: </strong>
                        {cat.skills.join(", ")}
                      </p>
                    ))}
                  </div>
                </section>
              ) : null}

              {/* Experience */}
              {tailored.upgraded_experience.length > 0 ? (
                <section>
                  <h3
                    className={cn(
                      "mb-2 border-b border-slate-200 pb-0.5 text-xs font-bold uppercase tracking-wider",
                      templateStyle === "modern" ? "text-indigo-800" : "text-slate-900"
                    )}
                  >
                    Experience
                  </h3>
                  <div className="space-y-3">
                    {tailored.upgraded_experience.map((ex, idx) => (
                      <div key={idx}>
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <p className="font-bold text-slate-950">
                            {ex.role}{" "}
                            <span className="font-medium text-slate-700">· {ex.organization}</span>
                          </p>
                          {ex.duration ? (
                            <span className="text-xs font-medium text-slate-500">{ex.duration}</span>
                          ) : null}
                        </div>
                        <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-800">
                          {ex.bullets.map((b, bIdx) => (
                            <li key={bIdx}>{b}</li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                </section>
              ) : null}

              {/* Projects */}
              {tailored.upgraded_projects.length > 0 ? (
                <section>
                  <h3
                    className={cn(
                      "mb-2 border-b border-slate-200 pb-0.5 text-xs font-bold uppercase tracking-wider",
                      templateStyle === "modern" ? "text-indigo-800" : "text-slate-900"
                    )}
                  >
                    Key Projects
                  </h3>
                  <div className="space-y-3">
                    {tailored.upgraded_projects.map((pr, idx) => (
                      <div key={idx}>
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <p className="font-bold text-slate-950">
                            {pr.title}
                            {pr.tech_stack.length > 0 ? (
                              <span className="font-normal text-slate-600">
                                {" "}
                                ({pr.tech_stack.join(", ")})
                              </span>
                            ) : null}
                          </p>
                          {pr.url ? (
                            <span className="break-all text-xs text-indigo-700 underline">{pr.url}</span>
                          ) : null}
                        </div>
                        <ul className="mt-1 list-disc space-y-1 pl-5 text-slate-800">
                          {pr.bullets.map((b, bIdx) => (
                            <li key={bIdx}>{b}</li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>
                </section>
              ) : null}

              {/* Education */}
              {tailored.education.length > 0 ? (
                <section>
                  <h3
                    className={cn(
                      "mb-1.5 border-b border-slate-200 pb-0.5 text-xs font-bold uppercase tracking-wider",
                      templateStyle === "modern" ? "text-indigo-800" : "text-slate-900"
                    )}
                  >
                    Education
                  </h3>
                  <ul className="list-disc space-y-1 pl-5 text-slate-800">
                    {tailored.education.map((ed, idx) => (
                      <li key={idx}>{ed}</li>
                    ))}
                  </ul>
                </section>
              ) : null}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
