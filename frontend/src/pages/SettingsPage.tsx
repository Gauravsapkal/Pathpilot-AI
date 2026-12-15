import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, Lock, LogOut, ShieldCheck } from "lucide-react";
import * as React from "react";
import { Link, useNavigate } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { NotificationPreferencesCard } from "@/components/shared/NotificationPreferencesCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, apiRequest } from "@/lib/api";
import { type AuthUser, useAuth } from "@/lib/auth";

export function SettingsPage() {
  const { user, logout, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = React.useState("privacy");
  const [aiConsent, setAiConsent] = React.useState(Boolean(user?.ai_data_consent));
  const [savedNotice, setSavedNotice] = React.useState(false);

  React.useEffect(() => {
    if (user) {
      setAiConsent(user.ai_data_consent);
    }
  }, [user]);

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

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <AppShell title="Settings & Privacy" mode={user?.role === "student" ? "student" : "admin"}>
      <Tabs
        value={tab}
        onValueChange={setTab}
        items={[
          { id: "privacy", label: "Privacy & AI Consent" },
          { id: "notifications", label: "Notifications" },
          { id: "security", label: "Account & Sessions" },
        ]}
      />

      {savedNotice ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          Privacy preference saved to PostgreSQL.
        </div>
      ) : null}

      {consentMutation.isError ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900">
          {consentMutation.error instanceof ApiError
            ? consentMutation.error.message
            : "Could not save privacy setting."}
        </div>
      ) : null}

      {tab === "privacy" ? (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                Privacy &amp; External AI Data Controls
              </CardTitle>
              <Badge variant={aiStatus?.gemini_configured ? "success" : "secondary"}>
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
              <Button asChild variant="outline">
                <Link to="/profile">Edit Student Profile</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {tab === "notifications" ? <NotificationPreferencesCard /> : null}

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
            <Button type="button" variant="destructive" onClick={() => void handleLogout()}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign Out &amp; Revoke Session
            </Button>
          </CardContent>
        </Card>
      ) : null}
    </AppShell>
  );
}
