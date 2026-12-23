import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, CheckCircle2, Lock, LogOut, ShieldCheck } from "lucide-react";
import * as React from "react";
import { Link, useNavigate } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { NotificationPreferencesCard } from "@/components/shared/NotificationPreferencesCard";
import { LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { type AuthUser, useAuth } from "@/lib/auth";
import { resolveWorkspaceMode } from "@/lib/workspace";

interface TpoProfileSettings {
  id: string;
  full_name: string;
  official_email: string;
  institution_name: string;
  department: string;
  designation: string;
  contact_number: string;
  approval_status: "pending" | "approved" | "rejected" | "suspended";
}

function TpoAccountSettingsView({ user, onLogout }: { user: AuthUser; onLogout: () => Promise<void> }) {
  const queryClient = useQueryClient();
  const [tab, setTab] = React.useState("profile");
  const [fullName, setFullName] = React.useState("");
  const [institutionName, setInstitutionName] = React.useState("");
  const [department, setDepartment] = React.useState("");
  const [designation, setDesignation] = React.useState("");
  const [contactNumber, setContactNumber] = React.useState("");
  const [savedNotice, setSavedNotice] = React.useState(false);

  const profileQuery = useQuery({
    queryKey: ["tpo", "profile"],
    queryFn: () => apiRequest<TpoProfileSettings>("/tpo/profile/me"),
  });
  const profile = profileQuery.data?.data;

  React.useEffect(() => {
    if (!profile) return;
    setFullName(profile.full_name);
    setInstitutionName(profile.institution_name);
    setDepartment(profile.department);
    setDesignation(profile.designation);
    setContactNumber(profile.contact_number);
  }, [profile]);

  const updateTpoProfileMutation = useMutation({
    mutationFn: () =>
      apiRequest<TpoProfileSettings>("/tpo/profile/me", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName.trim(),
          institution_name: institutionName.trim(),
          department: department.trim(),
          designation: designation.trim(),
          contact_number: contactNumber.trim(),
        }),
      }),
    onSuccess: () => {
      setSavedNotice(true);
      void queryClient.invalidateQueries({ queryKey: ["tpo", "profile"] });
      void queryClient.invalidateQueries({ queryKey: ["tpo", "dashboard"] });
    },
  });

  return (
    <AppShell title="TPO Account & Settings" mode="tpo">
      <Tabs
        value={tab}
        onValueChange={setTab}
        items={[
          { id: "profile", label: "Institutional Profile" },
          { id: "security", label: "Account & Sessions" },
        ]}
      />

      {savedNotice ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-400" aria-hidden="true" />
          Institutional TPO profile updated in PostgreSQL.
        </div>
      ) : null}

      {tab === "profile" ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2">
                <Building2 className="h-5 w-5 shrink-0 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
                Placement Officer Credentials
              </CardTitle>
              {profile ? (
                <Badge
                  variant={
                    profile.approval_status === "approved"
                      ? "success"
                      : profile.approval_status === "pending"
                        ? "warning"
                        : "danger"
                  }
                  className="shrink-0 capitalize"
                >
                  {profile.approval_status}
                </Badge>
              ) : null}
            </div>
            <CardDescription>
              Official TPO email: <strong>{profile?.official_email || user.email}</strong>
            </CardDescription>
          </CardHeader>
          <CardContent>
            {profileQuery.isPending ? (
              <LoadingState rows={3} />
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setSavedNotice(false);
                  updateTpoProfileMutation.mutate();
                }}
                className="grid gap-4 sm:grid-cols-2"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="settings-tpo-name">Officer Full Name</Label>
                  <Input
                    id="settings-tpo-name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-tpo-inst">College / Institution</Label>
                  <Input
                    id="settings-tpo-inst"
                    value={institutionName}
                    onChange={(e) => setInstitutionName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-tpo-dept">Department</Label>
                  <Input
                    id="settings-tpo-dept"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="settings-tpo-desig">Designation</Label>
                  <Input
                    id="settings-tpo-desig"
                    value={designation}
                    onChange={(e) => setDesignation(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="settings-tpo-phone">Contact Number</Label>
                  <Input
                    id="settings-tpo-phone"
                    value={contactNumber}
                    onChange={(e) => setContactNumber(e.target.value)}
                    required
                  />
                </div>

                {updateTpoProfileMutation.isError ? (
                  <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-900 dark:border dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200 sm:col-span-2">
                    {updateTpoProfileMutation.error instanceof ApiError
                      ? updateTpoProfileMutation.error.message
                      : "Could not save institutional details."}
                  </p>
                ) : null}

                <div className="flex flex-wrap gap-2 sm:col-span-2">
                  <Button type="submit" variant="accent" disabled={updateTpoProfileMutation.isPending}>
                    {updateTpoProfileMutation.isPending ? "Saving..." : "Save Institutional Profile"}
                  </Button>
                  <Button asChild variant="outline">
                    <Link to="/tpo">Back to TPO Portal</Link>
                  </Button>
                </div>
              </form>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "security" ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lock className="h-5 w-5 text-indigo-600 dark:text-cyan-300" aria-hidden="true" />
              TPO Session &amp; Password Security
            </CardTitle>
            <CardDescription>
              Signed in as <strong>{user.email}</strong> (Training &amp; Placement Officer ·{" "}
              {user.is_verified ? "Email Verified" : "Email Verification Pending"}).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm text-muted-foreground">
            <div className="rounded-xl border border-border bg-muted/35 p-4">
              <p className="font-semibold text-foreground">Role-Restricted Placement Governance</p>
              <p className="mt-1 text-xs leading-relaxed">
                TPO sessions are strictly scoped to institutional campus drives, applicants, and
                placement rounds. Platform administration remains isolated to authorized Administrators.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="destructive" onClick={() => void onLogout()}>
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Sign Out &amp; Revoke Session
              </Button>
              <Button asChild variant="outline">
                <Link to="/reset-password">Reset Password</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}
    </AppShell>
  );
}

export function SettingsPage() {
  const { user, logout, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = React.useState("privacy");
  const [aiConsent, setAiConsent] = React.useState(Boolean(user?.ai_data_consent));
  const [savedNotice, setSavedNotice] = React.useState(false);

  const mode = resolveWorkspaceMode(user?.role);

  React.useEffect(() => {
    if (user) {
      setAiConsent(user.ai_data_consent);
    }
  }, [user]);

  const handleLogout = async () => {
    await logout();
    navigate(user?.role === "tpo" ? "/tpo/login" : "/login");
  };

  if (user?.role === "tpo") {
    return <TpoAccountSettingsView user={user} onLogout={handleLogout} />;
  }

  return (
    <StudentAndAdminSettingsView
      user={user}
      mode={mode}
      tab={tab}
      setTab={setTab}
      aiConsent={aiConsent}
      setAiConsent={setAiConsent}
      savedNotice={savedNotice}
      setSavedNotice={setSavedNotice}
      refreshUser={refreshUser}
      onLogout={handleLogout}
    />
  );
}

function StudentAndAdminSettingsView({
  user,
  mode,
  tab,
  setTab,
  aiConsent,
  setAiConsent,
  savedNotice,
  setSavedNotice,
  refreshUser,
  onLogout,
}: {
  user: AuthUser | null;
  mode: "student" | "tpo" | "admin";
  tab: string;
  setTab: (next: string) => void;
  aiConsent: boolean;
  setAiConsent: (next: boolean) => void;
  savedNotice: boolean;
  setSavedNotice: (next: boolean) => void;
  refreshUser: () => Promise<AuthUser | null>;
  onLogout: () => Promise<void>;
}) {
  const aiStatusQuery = useQuery({
    queryKey: ["ai-status"],
    queryFn: () =>
      apiRequest<{
        configured_provider: string;
        active_provider_mode: string;
        gemini_configured: boolean;
        model: string;
      }>("/ai/status"),
    staleTime: 60_000,
  });
  const aiStatus = aiStatusQuery.data?.data;

  const consentMutation = useMutation({
    mutationFn: (nextConsent: boolean) =>
      apiRequest<AuthUser>("/users/me/preferences", {
        method: "PATCH",
        body: JSON.stringify({ ai_data_consent: nextConsent }),
      }),
    onSuccess: async () => {
      await refreshUser();
      setSavedNotice(true);
    },
  });

  return (
    <AppShell title="Settings & Privacy" mode={mode}>
      <Tabs
        value={tab}
        onValueChange={setTab}
        items={[
          { id: "privacy", label: "Privacy & AI Consent" },
          ...(user?.role === "student" ? [{ id: "notifications", label: "Notifications" }] : []),
          { id: "security", label: "Account & Sessions" },
        ]}
      />

      {savedNotice ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-400" aria-hidden="true" />
          Privacy preference saved to PostgreSQL.
        </div>
      ) : null}

      {consentMutation.isError ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
          {consentMutation.error instanceof ApiError
            ? consentMutation.error.message
            : "Could not save privacy setting."}
        </div>
      ) : null}

      {tab === "privacy" ? (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 shrink-0 text-indigo-600" aria-hidden="true" />
                Privacy &amp; External AI Data Controls
              </CardTitle>
              <Badge
                variant={aiStatus?.gemini_configured ? "success" : "secondary"}
                className="shrink-0 whitespace-nowrap"
              >
                {aiStatus?.gemini_configured
                  ? `Gemini Ready (${aiStatus.model})`
                  : "Rules Demo Mode"}
              </Badge>
            </div>
            <CardDescription>
              Explicit opt-in is required before resume text, practice interview answers, or
              minimized career context are sent to external LLM providers (Google Gemini).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-border p-4">
              <Checkbox
                className="mt-0.5"
                checked={aiConsent}
                onChange={(e) => {
                  setSavedNotice(false);
                  setAiConsent(e.target.checked);
                }}
              />
              <div className="space-y-1 text-sm">
                <p className="font-semibold text-foreground">
                  Allow minimized career context in AI Career Assistant
                </p>
                <p className="text-xs text-muted-foreground">
                  When disabled, PathPilot AI uses the local rules-based assistant and never sends
                  profile context to third-party LLM providers.
                </p>
              </div>
            </label>

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="accent"
                disabled={consentMutation.isPending}
                onClick={() => consentMutation.mutate(aiConsent)}
              >
                {consentMutation.isPending ? "Saving..." : "Save Privacy Settings"}
              </Button>
              {user?.role === "student" ? (
                <Button asChild variant="outline">
                  <Link to="/profile">Edit Student Profile</Link>
                </Button>
              ) : (
                <Button asChild variant="outline">
                  <Link to="/admin">Open Admin Portal</Link>
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {tab === "notifications" && user?.role === "student" ? <NotificationPreferencesCard /> : null}

      {tab === "security" ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lock className="h-5 w-5 text-indigo-600" aria-hidden="true" />
              Account &amp; Session Security
            </CardTitle>
            <CardDescription>
              Signed in as <strong>{user?.email}</strong> ({user?.role}).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm text-muted-foreground">
            <div className="rounded-xl border border-border bg-muted/35 p-4">
              <p className="font-semibold text-foreground">Active Session Safeguards</p>
              <p className="mt-1 text-xs leading-relaxed">
                Your access token stays strictly in React memory while your rotating refresh token
                is protected in an HttpOnly cookie.
              </p>
            </div>
            <Button type="button" variant="destructive" onClick={() => void onLogout()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign Out &amp; Revoke Session
            </Button>
          </CardContent>
        </Card>
      ) : null}
    </AppShell>
  );
}
