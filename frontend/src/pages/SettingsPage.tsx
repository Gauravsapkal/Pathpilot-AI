import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2, Lock, ShieldCheck, Sliders } from "lucide-react";
import * as React from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AppShell } from "@/components/shared/AppShell";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { DEMO_STUDENT_PROFILE } from "@/data/demoData";

const settingsSchema = z.object({
  fullName: z.string().min(2, "Name is required"),
  location: z.string().min(2, "Location is required"),
  weeklyHours: z.coerce.number().min(1).max(60),
  bio: z.string().max(300, "Keep summary under 300 characters"),
  aiDataConsent: z.boolean(),
  retainResumePdf: z.boolean(),
});

type SettingsFormValues = z.infer<typeof settingsSchema>;

export function SettingsPage() {
  const [tab, setTab] = React.useState("profile");
  const [savedNotice, setSavedNotice] = React.useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SettingsFormValues>({
    resolver: zodResolver(settingsSchema),
    defaultValues: {
      fullName: DEMO_STUDENT_PROFILE.fullName,
      location: DEMO_STUDENT_PROFILE.location,
      weeklyHours: DEMO_STUDENT_PROFILE.weeklyStudyHours,
      bio: "Undergraduate CSE student focusing on Python, SQL, and applied analytics.",
      aiDataConsent: false,
      retainResumePdf: false,
    },
  });

  const onSubmit = () => {
    setSavedNotice(true);
  };

  return (
    <AppShell title="Settings & Privacy" mode="student">
      <DemoBanner
        title="Settings UI Preview"
        description="Form controls and privacy consent switches are ready. Persistence to PostgreSQL activates in Phase 3."
      />

      <Tabs
        value={tab}
        onValueChange={setTab}
        items={[
          { id: "profile", label: "Profile Preferences" },
          { id: "privacy", label: "Privacy & AI Consent" },
          { id: "security", label: "Account Security" },
        ]}
      />

      {savedNotice ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          Settings preview validated locally (Phase 3 will persist updates via{" "}
          <code className="rounded bg-emerald-100 px-1 py-0.5 text-xs">PUT /api/v1/profiles/me</code>
          ).
        </div>
      ) : null}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        {tab === "profile" ? (
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <CardTitle>Profile &amp; Study Preferences</CardTitle>
                <Badge variant="demo">Demo Defaults</Badge>
              </div>
              <CardDescription>
                Private by default — never shown in any public student directory.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="set-name">Full name</Label>
                  <Input
                    id="set-name"
                    hasError={Boolean(errors.fullName)}
                    {...register("fullName")}
                  />
                  {errors.fullName ? (
                    <p className="text-xs text-red-600">{errors.fullName.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="set-location">Preferred location</Label>
                  <Input
                    id="set-location"
                    hasError={Boolean(errors.location)}
                    {...register("location")}
                  />
                  {errors.location ? (
                    <p className="text-xs text-red-600">{errors.location.message}</p>
                  ) : null}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="set-hours">Weekly study hours</Label>
                  <Input
                    id="set-hours"
                    type="number"
                    min={1}
                    max={60}
                    hasError={Boolean(errors.weeklyHours)}
                    {...register("weeklyHours")}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="set-currency">Preferred salary display</Label>
                  <Select id="set-currency" defaultValue="INR">
                    <option value="INR">INR (India-first)</option>
                    <option value="USD">USD (Global Remote)</option>
                  </Select>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="set-bio">Career focus summary</Label>
                <Textarea id="set-bio" hasError={Boolean(errors.bio)} {...register("bio")} />
                {errors.bio ? <p className="text-xs text-red-600">{errors.bio.message}</p> : null}
              </div>

              <Button type="submit" variant="accent">
                <Sliders className="h-4 w-4" aria-hidden="true" />
                Save Preferences Preview
              </Button>
            </CardContent>
          </Card>
        ) : null}

        {tab === "privacy" ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Privacy &amp; External AI Data Controls
              </CardTitle>
              <CardDescription>
                Explicit opt-in is required before any minimized profile context is sent to external
                LLMs.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-border p-4">
                <Checkbox className="mt-0.5" {...register("aiDataConsent")} />
                <div className="space-y-1 text-sm">
                  <p className="font-semibold text-foreground">
                    Allow minimized career context in AI Career Assistant
                  </p>
                  <p className="text-xs text-muted-foreground">
                    When disabled, PathPilot AI uses the local rules-based demo assistant and never
                    sends profile context to third-party LLM providers.
                  </p>
                </div>
              </label>

              <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-border p-4">
                <Checkbox className="mt-0.5" {...register("retainResumePdf")} />
                <div className="space-y-1 text-sm">
                  <p className="font-semibold text-foreground">
                    Opt-in to retain uploaded resume PDFs in private storage
                  </p>
                  <p className="text-xs text-muted-foreground">
                    By default, PDFs are deleted immediately after text extraction. Enable only if
                    you want archived copies in private encrypted object storage.
                  </p>
                </div>
              </label>

              <Button type="submit" variant="accent">
                Save Privacy Settings
              </Button>
            </CardContent>
          </Card>
        ) : null}

        {tab === "security" ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Lock className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Session &amp; Credential Safeguards
              </CardTitle>
              <CardDescription>
                Argon2id hashing, email verification gate, and HttpOnly refresh token rotation.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-muted-foreground">
              <div className="rounded-xl border border-border bg-muted/35 p-4">
                <p className="font-semibold text-foreground">Session Architecture</p>
                <p className="mt-1 text-xs leading-relaxed">
                  Access tokens stay strictly in memory while rotating refresh tokens live in
                  HttpOnly cookies scoped to authentication endpoints. Active session management
                  becomes live in Phase 3.
                </p>
              </div>
            </CardContent>
          </Card>
        ) : null}
      </form>
    </AppShell>
  );
}
