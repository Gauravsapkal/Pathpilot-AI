import { ShieldAlert, MailCheck } from "lucide-react";
import * as React from "react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { LoadingState } from "@/components/shared/States";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth, type UserRole } from "@/lib/auth";

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, isInitializing } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return (
      <div className="mx-auto max-w-3xl p-8">
        <LoadingState rows={4} />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  return <>{children}</>;
}

export function RequireVerified({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();

  if (user && !user.is_verified) {
    return (
      <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center px-4 py-12">
        <Card className="shadow-elevated">
          <CardHeader>
            <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700 dark:bg-indigo-500/20 dark:text-cyan-300">
              <MailCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle className="font-display text-xl">Email Verification Required</CardTitle>
            <CardDescription>
              Please verify <strong>{user.email}</strong> before accessing protected student tools.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button asChild variant="accent">
              <Link to={`/verify-email?email=${encodeURIComponent(user.email)}`}>
                Verify Email Now
              </Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/settings">Account Settings</Link>
            </Button>
          </CardContent>
        </Card>
      </main>
    );
  }

  return <>{children}</>;
}

export function RequireRole({
  allowedRoles,
  children,
}: {
  allowedRoles: UserRole[];
  children: React.ReactNode;
}) {
  const { user } = useAuth();

  if (!user || !allowedRoles.includes(user.role)) {
    return (
      <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center px-4 py-12">
        <Card className="border-red-200 shadow-soft dark:border-red-500/30">
          <CardHeader>
            <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-2xl bg-red-50 text-red-700 dark:bg-red-500/20 dark:text-red-300">
              <ShieldAlert className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle className="font-display text-xl">403 — Access Restricted</CardTitle>
            <CardDescription>
              Your account role ({user?.role ?? "guest"}) does not have permission to view this
              administrative workspace.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="default">
              <Link
                to={
                  user?.role === "tpo"
                    ? "/tpo"
                    : user?.role === "admin" || user?.role === "super_admin"
                      ? "/admin"
                      : "/dashboard"
                }
              >
                Return to Workspace
              </Link>
            </Button>
          </CardContent>
        </Card>
      </main>
    );
  }

  return <>{children}</>;
}
