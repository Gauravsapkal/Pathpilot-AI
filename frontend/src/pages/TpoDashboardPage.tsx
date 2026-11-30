import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, CheckCircle2, Clock, Save, ShieldAlert } from "lucide-react";
import * as React from "react";

import { AppShell } from "@/components/shared/AppShell";
import { ErrorState, LoadingState } from "@/components/shared/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, apiRequest } from "@/lib/api";
import { type TpoApprovalStatus } from "@/lib/auth";

interface TpoProfileData {
  id: string;
  user_id: string;
  full_name: string;
  official_email: string;
  institution_name: string;
  department: string;
  designation: string;
  contact_number: string;
  approval_status: TpoApprovalStatus;
  approved_at: string | null;
  rejection_reason: string | null;
  created_at: string;
  updated_at: string;
}

export function TpoDashboardPage() {
  const queryClient = useQueryClient();
  const profileQuery = useQuery({
    queryKey: ["tpo-profile-me"],
    queryFn: () => apiRequest<TpoProfileData>("/tpo/profile/me"),
  });

  const [fullName, setFullName] = React.useState("");
  const [institutionName, setInstitutionName] = React.useState("");
  const [department, setDepartment] = React.useState("");
  const [designation, setDesignation] = React.useState("");
  const [contactNumber, setContactNumber] = React.useState("");
  const [savedBanner, setSavedBanner] = React.useState(false);

  React.useEffect(() => {
    const p = profileQuery.data?.data;
    if (!p) return;
    setFullName(p.full_name);
    setInstitutionName(p.institution_name);
    setDepartment(p.department);
    setDesignation(p.designation);
    setContactNumber(p.contact_number);
  }, [profileQuery.data]);

  const updateMutation = useMutation({
    mutationFn: () =>
      apiRequest<TpoProfileData>("/tpo/profile/me", {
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
      setSavedBanner(true);
      void queryClient.invalidateQueries({ queryKey: ["tpo-profile-me"] });
    },
  });

  const profile = profileQuery.data?.data;

  return (
    <AppShell title="TPO Placement Portal" mode="tpo">
      {profileQuery.isPending ? (
        <LoadingState rows={4} />
      ) : profileQuery.isError || !profile ? (
        <ErrorState
          description={
            profileQuery.error instanceof ApiError
              ? profileQuery.error.message
              : "Could not load your TPO institutional profile."
          }
          onRetry={() => void profileQuery.refetch()}
        />
      ) : (
        <div className="space-y-6">
          <div
            role="status"
            className={
              profile.approval_status === "approved"
                ? "flex flex-col gap-2 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 sm:flex-row sm:items-center sm:justify-between"
                : profile.approval_status === "pending"
                  ? "flex flex-col gap-2 rounded-2xl border border-amber-200 bg-amber-50/70 p-4 sm:flex-row sm:items-center sm:justify-between"
                  : "flex flex-col gap-2 rounded-2xl border border-red-200 bg-red-50/70 p-4 sm:flex-row sm:items-center sm:justify-between"
            }
          >
            <div className="flex items-start gap-3">
              {profile.approval_status === "approved" ? (
                <CheckCircle2 className="mt-0.5 h-5 w-5 text-emerald-700" aria-hidden="true" />
              ) : profile.approval_status === "pending" ? (
                <Clock className="mt-0.5 h-5 w-5 text-amber-700" aria-hidden="true" />
              ) : (
                <ShieldAlert className="mt-0.5 h-5 w-5 text-red-700" aria-hidden="true" />
              )}
              <div>
                <p className="text-sm font-semibold text-foreground">
                  {profile.approval_status === "approved"
                    ? "Institutional TPO Account Approved"
                    : profile.approval_status === "pending"
                      ? "Pending Administrator Approval"
                      : `TPO Account ${profile.approval_status}`}
                </p>
                <p className="text-xs text-muted-foreground">
                  {profile.approval_status === "approved"
                    ? `${profile.institution_name} is authorized to manage campus placements once Phase C opportunity workflows are enabled.`
                    : profile.approval_status === "pending"
                      ? "An administrator must approve your institutional account before you can publish placement drives and job openings."
                      : (profile.rejection_reason ??
                        "Contact a platform administrator to review your institutional placement status.")}
                </p>
              </div>
            </div>
            <Badge
              variant={
                profile.approval_status === "approved"
                  ? "success"
                  : profile.approval_status === "pending"
                    ? "demo"
                    : "danger"
              }
              className="w-fit capitalize"
            >
              {profile.approval_status}
            </Badge>
          </div>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Building2 className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                <div>
                  <CardTitle>Institutional Placement Profile</CardTitle>
                  <CardDescription>
                    Registered official email: <strong>{profile.official_email}</strong>
                  </CardDescription>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {savedBanner ? (
                <p
                  role="status"
                  className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm text-emerald-900"
                >
                  TPO profile updated cleanly.
                </p>
              ) : null}

              {updateMutation.isError ? (
                <p
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-sm text-red-900"
                >
                  {updateMutation.error instanceof ApiError
                    ? updateMutation.error.message
                    : "Failed to save profile changes."}
                </p>
              ) : null}

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setSavedBanner(false);
                  updateMutation.mutate();
                }}
                className="grid gap-4 sm:grid-cols-2"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-prof-name">Officer full name</Label>
                  <Input
                    id="tpo-prof-name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tpo-prof-inst">College / Institution</Label>
                  <Input
                    id="tpo-prof-inst"
                    value={institutionName}
                    onChange={(e) => setInstitutionName(e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tpo-prof-dept">Department</Label>
                  <Input
                    id="tpo-prof-dept"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tpo-prof-desig">Designation</Label>
                  <Input
                    id="tpo-prof-desig"
                    value={designation}
                    onChange={(e) => setDesignation(e.target.value)}
                    required
                  />
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="tpo-prof-contact">Contact number</Label>
                  <Input
                    id="tpo-prof-contact"
                    value={contactNumber}
                    onChange={(e) => setContactNumber(e.target.value)}
                    required
                  />
                </div>

                <div className="sm:col-span-2">
                  <Button type="submit" variant="accent" disabled={updateMutation.isPending}>
                    <Save className="h-4 w-4" aria-hidden="true" />
                    {updateMutation.isPending ? "Saving..." : "Save Institutional Profile"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
