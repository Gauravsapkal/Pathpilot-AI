import { AlertCircle, CheckCircle2, MailCheck } from "lucide-react";
import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const initialToken = searchParams.get("token") ?? "";
  const initialEmail = searchParams.get("email") ?? "";

  const [token, setToken] = React.useState(initialToken);
  const [email, setEmail] = React.useState(initialEmail);
  const [statusMessage, setStatusMessage] = React.useState<string | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [isResending, setIsResending] = React.useState(false);
  const autoSubmittedTokenRef = React.useRef<string | null>(null);

  const { refreshUser } = useAuth();

  const submitVerify = React.useCallback(
    async (rawToken: string) => {
      const cleanedToken = rawToken.trim();
      if (!cleanedToken) return;
      setErrorMessage(null);
      setStatusMessage(null);
      setIsSubmitting(true);
      try {
        await apiRequest("/auth/verify-email", {
          method: "POST",
          skipAuthRefresh: true,
          body: JSON.stringify({ token: cleanedToken }),
        });
        await refreshUser();
        setStatusMessage("Email verified successfully! You can now sign in and access your workspace.");
      } catch (err) {
        setErrorMessage(err instanceof ApiError ? err.message : "Verification failed.");
      } finally {
        setIsSubmitting(false);
      }
    },
    [refreshUser]
  );

  React.useEffect(() => {
    if (initialToken && autoSubmittedTokenRef.current !== initialToken.trim()) {
      autoSubmittedTokenRef.current = initialToken.trim();
      setToken(initialToken);
      void submitVerify(initialToken);
    }
  }, [initialToken, submitVerify]);

  React.useEffect(() => {
    if (initialEmail) {
      setEmail(initialEmail);
    }
  }, [initialEmail]);

  const handleResend = async () => {
    const cleanedEmail = email.trim();
    if (!cleanedEmail) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setIsResending(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/resend-verification", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({ email: cleanedEmail }),
      });
      setStatusMessage(res.data.message);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Could not resend verification.");
    } finally {
      setIsResending(false);
    }
  };

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="mx-auto flex w-full max-w-lg flex-1 flex-col justify-center px-4 py-12"
      >
        <Card className="shadow-elevated">
          <CardHeader>
            <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700 dark:bg-indigo-500/20 dark:text-cyan-300">
              <MailCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle className="font-display text-2xl font-bold">Verify your email</CardTitle>
            <CardDescription>
              Paste the verification token from your email (or click the link sent to your inbox).
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-5">
            {statusMessage ? (
              <div
                role="status"
                className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-950 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
              >
                <div className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-400" />
                  <span>{statusMessage}</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button asChild size="sm" variant="default">
                    <Link to="/dashboard">Open Dashboard</Link>
                  </Button>
                  <Button asChild size="sm" variant="outline">
                    <Link to="/login">Sign In</Link>
                  </Button>
                </div>
              </div>
            ) : null}

            {errorMessage ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700 dark:text-red-400" />
                <span>{errorMessage}</span>
              </div>
            ) : null}

            <div className="space-y-2">
              <Label htmlFor="verify-token">Verification token</Label>
              <Input
                id="verify-token"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste verification token"
              />
              <Button
                type="button"
                variant="accent"
                className="w-full"
                disabled={isSubmitting || !token.trim()}
                onClick={() => void submitVerify(token)}
              >
                {isSubmitting ? "Verifying..." : "Verify Email Token"}
              </Button>
            </div>

            <div className="space-y-2 border-t border-border pt-4">
              <Label htmlFor="resend-email">Need a fresh verification link?</Label>
              <div className="flex gap-2">
                <Input
                  id="resend-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="student@college.edu"
                />
                <Button
                  type="button"
                  variant="outline"
                  disabled={isResending || !email.trim()}
                  onClick={() => void handleResend()}
                >
                  {isResending ? "Sending..." : "Resend"}
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      </main>

      <PublicFooter />
    </div>
  );
}
