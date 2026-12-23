import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Award,
  CheckCircle2,
  Copy,
  ExternalLink,
  Eye,
  EyeOff,
  FileUp,
  Plus,
  Save,
  Share2,
  Trash2,
} from "lucide-react";
import * as React from "react";
import { Link } from "react-router-dom";

import { OAuthButtons } from "@/components/shared/OAuthButtons";
import { ResumeAutofillModal } from "@/components/profile/ResumeAutofillModal";
import { AppShell } from "@/components/shared/AppShell";
import { SkillVerificationModal } from "@/components/skills/SkillVerificationModal";
import { ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { ApiError, apiRequest } from "@/lib/api";
import { type EducationLevel } from "@/lib/auth";

export interface StudentSkillEntry {
  name: string;
  proficiency: "beginner" | "intermediate" | "advanced";
  years_experience: number | null;
}

export interface StudentProfileData {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  education_level: EducationLevel;
  institution: string | null;
  branch: string | null;
  graduation_year: number | null;
  location: string | null;
  skills: Array<{
    skill_id: string;
    slug: string;
    name: string;
    proficiency: "beginner" | "intermediate" | "advanced";
    years_experience: number | null;
    is_verified?: boolean;
    verified_at?: string | null;
    is_portfolio_visible?: boolean;
  }>;
  interests: string[];
  projects: Array<{ title: string; description: string; url?: string | null }>;
  experience: Array<{ role: string; organization: string; duration: string }>;
  career_preferences: {
    target_roles: string[];
    work_modes: Array<"remote" | "hybrid" | "onsite">;
    preferred_locations: string[];
    weekly_study_hours: number;
    cgpa?: number | null;
    percentage?: number | null;
    active_backlogs?: number | null;
    contact_phone?: string | null;
  };
  completion_pct: number;
  portfolio_slug?: string | null;
  updated_at: string;
}

export function ProfilePage() {
  const queryClient = useQueryClient();
  const profileQuery = useQuery({
    queryKey: ["student-profile-me"],
    queryFn: () => apiRequest<StudentProfileData>("/profiles/me"),
  });

  const [fullName, setFullName] = React.useState("");
  const [educationLevel, setEducationLevel] = React.useState<EducationLevel>("undergraduate");
  const [institution, setInstitution] = React.useState("");
  const [branch, setBranch] = React.useState("");
  const [graduationYear, setGraduationYear] = React.useState("");
  const [location, setLocation] = React.useState("");
  const [contactPhone, setContactPhone] = React.useState("");
  const [interestsText, setInterestsText] = React.useState("");
  const [targetRolesText, setTargetRolesText] = React.useState("");
  const [weeklyHours, setWeeklyHours] = React.useState("10");
  const [skills, setSkills] = React.useState<StudentSkillEntry[]>([]);
  const [newSkillName, setNewSkillName] = React.useState("");
  const [newSkillProficiency, setNewSkillProficiency] = React.useState<
    "beginner" | "intermediate" | "advanced"
  >("intermediate");
  const [projects, setProjects] = React.useState<
    Array<{ title: string; description: string; url?: string | null }>
  >([]);
  const [newProjectTitle, setNewProjectTitle] = React.useState("");
  const [savedBanner, setSavedBanner] = React.useState(false);
  const [autofillOpen, setAutofillOpen] = React.useState(false);
  const [autofillAppliedBanner, setAutofillAppliedBanner] = React.useState(false);
  const [slugInput, setSlugInput] = React.useState("");
  const [slugBanner, setSlugBanner] = React.useState<string | null>(null);
  const [copiedLink, setCopiedLink] = React.useState(false);
  const [quizSkillSlug, setQuizSkillSlug] = React.useState<string | null>(null);

  React.useEffect(() => {
    const p = profileQuery.data?.data;
    if (!p) return;
    setFullName(p.full_name);
    setEducationLevel(p.education_level);
    setInstitution(p.institution ?? "");
    setBranch(p.branch ?? "");
    setGraduationYear(p.graduation_year ? String(p.graduation_year) : "");
    setLocation(p.location ?? "");
    setContactPhone(p.career_preferences.contact_phone ?? "");
    setInterestsText(p.interests.join(", "));
    setTargetRolesText(p.career_preferences.target_roles.join(", "));
    setWeeklyHours(String(p.career_preferences.weekly_study_hours || 10));
    setSlugInput(p.portfolio_slug ?? "");
    setSkills(
      p.skills.map((s) => ({
        name: s.name,
        proficiency: s.proficiency,
        years_experience: s.years_experience,
      }))
    );
    setProjects(p.projects);
  }, [profileQuery.data]);

  const saveMutation = useMutation({
    mutationFn: () =>
      apiRequest<StudentProfileData>("/profiles/me", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName.trim(),
          education_level: educationLevel,
          institution: institution.trim() || null,
          branch: branch.trim() || null,
          graduation_year: graduationYear ? Number(graduationYear) : null,
          location: location.trim() || null,
          skills,
          interests: interestsText
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          projects,
          experience: profileQuery.data?.data.experience ?? [],
          career_preferences: {
            target_roles: targetRolesText
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean),
            work_modes: ["remote", "hybrid"],
            preferred_locations: location.trim() ? [location.trim()] : [],
            weekly_study_hours: Math.max(1, Math.min(60, Number(weeklyHours) || 10)),
            cgpa: profileQuery.data?.data.career_preferences?.cgpa ?? null,
            percentage: profileQuery.data?.data.career_preferences?.percentage ?? null,
            active_backlogs: profileQuery.data?.data.career_preferences?.active_backlogs ?? null,
            contact_phone: contactPhone.trim() || null,
          },
        }),
      }),
    onSuccess: (res) => {
      queryClient.setQueryData(["student-profile-me"], res);
      setSavedBanner(true);
    },
  });

  const slugMutation = useMutation({
    mutationFn: (rawSlug: string | null) =>
      apiRequest<StudentProfileData>("/profiles/me/portfolio-slug", {
        method: "PATCH",
        body: JSON.stringify({ portfolio_slug: rawSlug }),
      }),
    onSuccess: (res) => {
      queryClient.setQueryData(["student-profile-me"], res);
      setSlugBanner(
        res.data.portfolio_slug
          ? `Public portfolio published at /portfolio/${res.data.portfolio_slug}`
          : "Public portfolio URL cleared."
      );
    },
  });

  const skillVisibilityMutation = useMutation({
    mutationFn: ({ skillId, visible }: { skillId: string; visible: boolean }) =>
      apiRequest<StudentProfileData>(`/profiles/me/skills/${skillId}/visibility`, {
        method: "PATCH",
        body: JSON.stringify({ is_portfolio_visible: visible }),
      }),
    onSuccess: (res) => {
      queryClient.setQueryData(["student-profile-me"], res);
    },
  });

  const oauthConnsQuery = useQuery({
    queryKey: ["oauth-connections"],
    queryFn: () =>
      apiRequest<
        Array<{
          provider: string;
          provider_username: string | null;
          email: string | null;
          connected_at: string;
        }>
      >("/auth/oauth/connections"),
  });

  const disconnectOAuthMutation = useMutation({
    mutationFn: (provider: string) =>
      apiRequest(`/auth/oauth/${provider}`, { method: "DELETE" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["oauth-connections"] });
    },
  });

  const addSkill = () => {
    const clean = newSkillName.trim();
    if (!clean) return;
    if (skills.some((s) => s.name.toLowerCase() === clean.toLowerCase())) return;
    setSkills((prev) => [...prev, { name: clean, proficiency: newSkillProficiency, years_experience: 1 }]);
    setNewSkillName("");
  };

  const addProject = () => {
    const clean = newProjectTitle.trim();
    if (!clean) return;
    setProjects((prev) => [...prev, { title: clean, description: "Student portfolio project" }]);
    setNewProjectTitle("");
  };

  if (profileQuery.isPending) {
    return (
      <AppShell title="My Student Profile" mode="student">
        <LoadingState rows={5} />
      </AppShell>
    );
  }

  if (profileQuery.isError) {
    return (
      <AppShell title="My Student Profile" mode="student">
        <ErrorState
          description={
            profileQuery.error instanceof ApiError
              ? profileQuery.error.message
              : "Could not load your student profile."
          }
          onRetry={() => void profileQuery.refetch()}
        />
      </AppShell>
    );
  }

  const profile = profileQuery.data.data;

  return (
    <AppShell title="My Student Profile" mode="student">
      <Card className="border-indigo-100 dark:border-cyan-400/20">
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="font-display text-xl">Profile Completion</CardTitle>
            <CardDescription>
              Your profile stays private by default and powers personalized recommendations.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" variant="outline" size="sm" onClick={() => setAutofillOpen(true)}>
              <FileUp className="h-4 w-4" aria-hidden="true" />
              Autofill from Resume
            </Button>
            <Badge variant="default" className="w-fit text-sm">
              {profile.completion_pct}% Complete
            </Badge>
          </div>
        </CardHeader>
        <CardContent>
          <Progress value={profile.completion_pct} label="Profile completion percentage" />
        </CardContent>
      </Card>

      {autofillAppliedBanner ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-cyan-200 bg-cyan-50/80 px-4 py-3 text-sm text-cyan-950 dark:border-cyan-400/30 dark:bg-cyan-500/10 dark:text-cyan-100"
        >
          <CheckCircle2 className="h-4 w-4 text-cyan-700 dark:text-cyan-300" aria-hidden="true" />
          Resume fields merged safely into your profile ({profile.completion_pct}% complete).
        </div>
      ) : null}

      {savedBanner ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 text-emerald-700 dark:text-emerald-400" aria-hidden="true" />
          Profile saved to PostgreSQL ({profile.completion_pct}% complete).
        </div>
      ) : null}

      {saveMutation.isError ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
          {saveMutation.error instanceof ApiError
            ? saveMutation.error.message
            : "Could not save profile."}
        </div>
      ) : null}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSavedBanner(false);
          saveMutation.mutate();
        }}
        className="space-y-6"
      >
        <Card>
          <CardHeader>
            <CardTitle>Academic &amp; Location Details</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="prof-name">Full name</Label>
              <Input
                id="prof-name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="prof-edu">Education level</Label>
              <Select
                id="prof-edu"
                value={educationLevel}
                onChange={(e) => setEducationLevel(e.target.value as EducationLevel)}
              >
                <option value="class_10">School (Class 10)</option>
                <option value="class_12">School (Class 12)</option>
                <option value="diploma">Diploma</option>
                <option value="undergraduate">Undergraduate</option>
                <option value="postgraduate">Postgraduate</option>
                <option value="graduate_fresher">Graduate / Fresher</option>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="prof-inst">Institution</Label>
              <Input
                id="prof-inst"
                value={institution}
                onChange={(e) => setInstitution(e.target.value)}
                placeholder="e.g., Pune Institute of Technology"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="prof-branch">Branch / Stream</Label>
              <Input
                id="prof-branch"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                placeholder="e.g., Computer Science"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="prof-year">Graduation year</Label>
              <Input
                id="prof-year"
                type="number"
                value={graduationYear}
                onChange={(e) => setGraduationYear(e.target.value)}
                placeholder="2027"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="prof-loc">Location</Label>
              <Input
                id="prof-loc"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Pune, India"
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="prof-phone">Mobile number (shared on campus placement drives)</Label>
              <Input
                id="prof-phone"
                type="tel"
                value={contactPhone}
                onChange={(e) => setContactPhone(e.target.value)}
                placeholder="+91 98765 43210"
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Technical Skills &amp; Proficiency</CardTitle>
            <CardDescription>Add skills used in Phase 5 career recommendations.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                value={newSkillName}
                onChange={(e) => setNewSkillName(e.target.value)}
                placeholder="Skill name (e.g., Python, SQL, React)"
                aria-label="New skill name"
              />
              <Select
                value={newSkillProficiency}
                onChange={(e) =>
                  setNewSkillProficiency(
                    e.target.value as "beginner" | "intermediate" | "advanced"
                  )
                }
                aria-label="New skill proficiency"
                className="sm:w-44"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </Select>
              <Button type="button" variant="outline" onClick={addSkill}>
                <Plus className="h-4 w-4" aria-hidden="true" />
                Add Skill
              </Button>
            </div>

            <div className="flex flex-wrap gap-2">
              {skills.map((skill) => {
                const savedMeta = profile.skills.find(
                  (ps) => ps.name.toLowerCase() === skill.name.toLowerCase()
                );
                return (
                  <span
                    key={skill.name}
                    className="inline-flex max-w-full flex-wrap items-center gap-2 rounded-full border border-border bg-secondary px-3 py-1 text-xs font-medium text-secondary-foreground"
                  >
                    <span>
                      {skill.name} · <strong className="capitalize">{skill.proficiency}</strong>
                    </span>
                    {savedMeta?.is_verified ? (
                      <Badge variant="success" className="gap-0.5 px-1.5 py-0 text-[10px]">
                        <Award className="h-2.5 w-2.5" aria-hidden="true" />
                        Verified
                      </Badge>
                    ) : savedMeta ? (
                      <button
                        type="button"
                        onClick={() => setQuizSkillSlug(savedMeta.slug)}
                        className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700 hover:bg-indigo-100 dark:bg-indigo-500/20 dark:text-indigo-200"
                      >
                        Verify
                      </button>
                    ) : null}
                    {savedMeta ? (
                      <button
                        type="button"
                        aria-label={`Toggle public visibility for ${skill.name}`}
                        title={
                          savedMeta.is_portfolio_visible === false
                            ? "Hidden on public portfolio"
                            : "Visible on public portfolio"
                        }
                        onClick={() =>
                          skillVisibilityMutation.mutate({
                            skillId: savedMeta.skill_id,
                            visible: savedMeta.is_portfolio_visible === false,
                          })
                        }
                        className="rounded-full p-0.5 hover:bg-indigo-200/70"
                      >
                        {savedMeta.is_portfolio_visible === false ? (
                          <EyeOff className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
                        ) : (
                          <Eye className="h-3 w-3 text-indigo-600" aria-hidden="true" />
                        )}
                      </button>
                    ) : null}
                    <button
                      type="button"
                      aria-label={`Remove ${skill.name}`}
                      onClick={() => setSkills((prev) => prev.filter((s) => s.name !== skill.name))}
                      className="rounded-full p-0.5 hover:bg-indigo-200/70"
                    >
                      <Trash2 className="h-3 w-3" aria-hidden="true" />
                    </button>
                  </span>
                );
              })}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Interests, Projects &amp; Career Preferences</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="prof-interests">Interests (comma-separated)</Label>
                <Input
                  id="prof-interests"
                  value={interestsText}
                  onChange={(e) => setInterestsText(e.target.value)}
                  placeholder="Data Analytics, Backend APIs, Cloud"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="prof-targets">Target career roles (comma-separated)</Label>
                <Input
                  id="prof-targets"
                  value={targetRolesText}
                  onChange={(e) => setTargetRolesText(e.target.value)}
                  placeholder="Data Analyst, Python Developer"
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="prof-hours">Weekly study hours</Label>
                <Input
                  id="prof-hours"
                  type="number"
                  min={1}
                  max={60}
                  value={weeklyHours}
                  onChange={(e) => setWeeklyHours(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="prof-proj">Add a project title</Label>
                <div className="flex gap-2">
                  <Input
                    id="prof-proj"
                    value={newProjectTitle}
                    onChange={(e) => setNewProjectTitle(e.target.value)}
                    placeholder="e.g., Sales SQL Dashboard"
                  />
                  <Button type="button" variant="outline" onClick={addProject}>
                    Add
                  </Button>
                </div>
              </div>
            </div>

            {projects.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {projects.map((proj, idx) => (
                  <Badge key={`${proj.title}-${idx}`} variant="outline" className="gap-1.5 py-1">
                    {proj.title}
                    <button
                      type="button"
                      aria-label={`Remove ${proj.title}`}
                      onClick={() => setProjects((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </Badge>
                ))}
              </div>
            ) : null}

            <Button type="submit" variant="accent" disabled={saveMutation.isPending}>
              <Save className="h-4 w-4" aria-hidden="true" />
              {saveMutation.isPending ? "Saving..." : "Save Profile"}
            </Button>
          </CardContent>
        </Card>
      </form>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Share2 className="h-5 w-5 text-indigo-600" aria-hidden="true" />
            Public Portfolio Showcase URL
          </CardTitle>
          <CardDescription>
            Claim a custom shareable URL (e.g. /portfolio/your-name) showing verified skills and
            portfolio-visible projects without exposing private contact email.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {slugBanner ? (
            <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200">
              {slugBanner}
            </p>
          ) : null}
          {slugMutation.isError ? (
            <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
              {slugMutation.error instanceof ApiError
                ? slugMutation.error.message
                : "Could not save portfolio slug."}
            </p>
          ) : null}
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <Input
              aria-label="Public portfolio slug"
              placeholder={
                fullName
                  ? fullName.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")
                  : "aarav-sharma-dev"
              }
              value={slugInput}
              onChange={(e) => setSlugInput(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  const suggested = (fullName || "student")
                    .toLowerCase()
                    .replace(/[^a-z0-9]+/g, "-")
                    .replace(/^-|-$/g, "");
                  setSlugInput(suggested || "student-portfolio");
                }}
              >
                Auto-Suggest
              </Button>
              <Button
                type="button"
                variant="accent"
                disabled={slugMutation.isPending}
                onClick={() => slugMutation.mutate(slugInput.trim() || null)}
              >
                {slugMutation.isPending ? "Saving..." : "Save Portfolio URL"}
              </Button>
            </div>
          </div>

          {profile.portfolio_slug ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/30 px-3.5 py-2.5 text-xs">
              <Link
                to={`/portfolio/${profile.portfolio_slug}`}
                className="inline-flex min-w-0 items-center gap-1.5 break-all font-semibold text-indigo-600 hover:underline dark:text-cyan-300"
              >
                /portfolio/{profile.portfolio_slug}
                <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              </Link>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  const url = `${window.location.origin}/portfolio/${profile.portfolio_slug}`;
                  void navigator.clipboard?.writeText(url);
                  setCopiedLink(true);
                  setTimeout(() => setCopiedLink(false), 2000);
                }}
              >
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                {copiedLink ? "Copied!" : "Copy Share Link"}
              </Button>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Connected Accounts (GitHub &amp; Google)</CardTitle>
          <CardDescription>
            Link external OAuth accounts for 1-click sign-in and GitHub repository portfolio import.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {(oauthConnsQuery.data?.data ?? []).length > 0 ? (
            <div className="space-y-2.5">
              {(oauthConnsQuery.data?.data ?? []).map((conn) => (
                <div
                  key={conn.provider}
                  className="flex flex-col gap-2.5 rounded-xl border border-border bg-muted/30 p-3 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex min-w-0 flex-wrap items-center gap-2">
                    <Badge variant="success" className="shrink-0 whitespace-nowrap capitalize">
                      {conn.provider} Connected
                    </Badge>
                    <span className="min-w-0 break-all font-medium text-foreground/85 sm:truncate">
                      {conn.provider_username || conn.email}
                    </span>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    className="w-full shrink-0 sm:w-auto"
                    disabled={disconnectOAuthMutation.isPending}
                    onClick={() => disconnectOAuthMutation.mutate(conn.provider)}
                  >
                    Disconnect
                  </Button>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">No social accounts linked yet.</p>
          )}
          <OAuthButtons linkAccount />
        </CardContent>
      </Card>

      <ResumeAutofillModal
        open={autofillOpen}
        onClose={() => setAutofillOpen(false)}
        onApplied={(updated) => {
          queryClient.setQueryData(["student-profile-me"], (prev: { data: StudentProfileData; meta: { request_id: string } } | undefined) => ({
            data: updated,
            meta: prev?.meta ?? { request_id: "-" },
          }));
          setAutofillAppliedBanner(true);
        }}
      />

      <SkillVerificationModal
        skillSlug={quizSkillSlug}
        onClose={() => setQuizSkillSlug(null)}
      />
    </AppShell>
  );
}
