import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BellRing, CheckCircle2 } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, apiRequest } from "@/lib/api";

interface NotificationPreferenceData {
  tpo_opportunities_in_app: boolean;
  tpo_opportunities_email: boolean;
  include_jobs: boolean;
  include_internships: boolean;
  preferred_locations: string[];
}

export function NotificationPreferencesCard() {
  const queryClient = useQueryClient();
  const [inApp, setInApp] = React.useState(true);
  const [emailEnabled, setEmailEnabled] = React.useState(true);
  const [includeJobs, setIncludeJobs] = React.useState(true);
  const [includeInternships, setIncludeInternships] = React.useState(true);
  const [locationsText, setLocationsText] = React.useState("");
  const [savedOk, setSavedOk] = React.useState(false);

  const prefQuery = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => apiRequest<NotificationPreferenceData>("/notifications/preferences"),
  });

  React.useEffect(() => {
    const p = prefQuery.data?.data;
    if (!p) return;
    setInApp(p.tpo_opportunities_in_app);
    setEmailEnabled(p.tpo_opportunities_email);
    setIncludeJobs(p.include_jobs);
    setIncludeInternships(p.include_internships);
    setLocationsText((p.preferred_locations ?? []).join(", "));
  }, [prefQuery.data]);

  const saveMutation = useMutation({
    mutationFn: () =>
      apiRequest<NotificationPreferenceData>("/notifications/preferences", {
        method: "PUT",
        body: JSON.stringify({
          tpo_opportunities_in_app: inApp,
          tpo_opportunities_email: emailEnabled,
          include_jobs: includeJobs,
          include_internships: includeInternships,
          preferred_locations: locationsText
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean)
            .slice(0, 10),
        }),
      }),
    onSuccess: () => {
      setSavedOk(true);
      void queryClient.invalidateQueries({ queryKey: ["notification-preferences"] });
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <BellRing className="h-5 w-5 text-indigo-600" aria-hidden="true" />
          Campus TPO Opportunity Notification Preferences
        </CardTitle>
        <CardDescription>
          Control how eligible TPO-posted drives and internships notify your account without
          duplicate alerts.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-border p-3 text-sm">
            <Checkbox
              checked={inApp}
              onChange={(e) => {
                setSavedOk(false);
                setInApp(e.target.checked);
              }}
            />
            <span>In-app Notification Centre alerts</span>
          </label>
          <label className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-border p-3 text-sm">
            <Checkbox
              checked={emailEnabled}
              onChange={(e) => {
                setSavedOk(false);
                setEmailEnabled(e.target.checked);
              }}
            />
            <span>Email alerts for matching drives</span>
          </label>
          <label className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-border p-3 text-sm">
            <Checkbox
              checked={includeJobs}
              onChange={(e) => {
                setSavedOk(false);
                setIncludeJobs(e.target.checked);
              }}
            />
            <span>Full-time jobs & placement drives</span>
          </label>
          <label className="flex cursor-pointer items-center gap-2.5 rounded-xl border border-border p-3 text-sm">
            <Checkbox
              checked={includeInternships}
              onChange={(e) => {
                setSavedOk(false);
                setIncludeInternships(e.target.checked);
              }}
            />
            <span>Internships & apprenticeships</span>
          </label>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="notif-pref-locations">Preferred Locations (optional, comma-separated)</Label>
          <Input
            id="notif-pref-locations"
            placeholder="Pune, Bengaluru, Remote"
            value={locationsText}
            onChange={(e) => {
              setSavedOk(false);
              setLocationsText(e.target.value);
            }}
          />
        </div>

        {saveMutation.isError ? (
          <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-900 dark:border dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
            {saveMutation.error instanceof ApiError
              ? saveMutation.error.message
              : "Could not save notification preferences."}
          </p>
        ) : null}

        {savedOk ? (
          <p className="flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-2 text-xs text-emerald-900 dark:border dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200">
            <CheckCircle2 className="h-4 w-4 text-emerald-700 dark:text-emerald-400" aria-hidden="true" />
            Notification preferences saved.
          </p>
        ) : null}

        <Button
          type="button"
          variant="accent"
          disabled={saveMutation.isPending}
          onClick={() => saveMutation.mutate()}
        >
          {saveMutation.isPending ? "Saving..." : "Save Notification Preferences"}
        </Button>
      </CardContent>
    </Card>
  );
}
