import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, Eye, EyeOff, Lock, Mail } from "lucide-react";
import * as React from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";

import { OAuthButtons } from "@/components/shared/OAuthButtons";
import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { ApiError, apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const [showPassword, setShowPassword] = React.useState(false);
  const [serverError, setServerError] = React.useState<string | null>(null);
  const [resetModalOpen, setResetModalOpen] = React.useState(false);
  const [resetEmail, setResetEmail] = React.useState("");
  const [resetMessage, setResetMessage] = React.useState<string | null>(null);
  const [resetError, setResetError] = React.useState<string | null>(null);
  const [resetSubmitting, setResetSubmitting] = React.useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectFrom = (location.state as { from?: string } | null)?.from;

  const {
    register,
    handleSubmit,
    getValues,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const user = await login(values.email, values.password);
      if (!user.is_verified) {
        navigate(`/verify-email?email=${encodeURIComponent(user.email)}`, { replace: true });
        return;
      }
      if (redirectFrom) {
        navigate(redirectFrom, { replace: true });
        return;
      }
      navigate(
        user.role === "student" ? "/dashboard" : user.role === "tpo" ? "/tpo" : "/admin",
        { replace: true }
      );
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Unable to sign in right now. Please try again.");
      }
    }
  };

  const handleForgotPassword = async () => {
    const trimmed = resetEmail.trim();
    if (!trimmed) {
      setResetError("Please enter your registered email address.");
      return;
    }
    setResetError(null);
    setResetSubmitting(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/forgot-password", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({ email: trimmed }),
      });
      setResetMessage(res.data.message);
    } catch (err) {
      setResetError(err instanceof ApiError ? err.message : "Could not submit reset request.");
    } finally {
      setResetSubmitting(false);
    }
  };

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="animate-fade-in-up mx-auto flex w-full max-w-lg flex-1 flex-col justify-center px-4 py-12 sm:px-6"
      >
        <Card className="shadow-elevated">
          <CardHeader className="space-y-1.5">
            <CardTitle className="font-display text-2xl font-bold">Welcome back</CardTitle>
            <CardDescription>
              Sign in with your verified PathPilot AI account to access your workspace.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-5">
            {serverError ? (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700 dark:text-red-400" aria-hidden="true" />
                <span>{serverError}</span>
              </div>
            ) : null}

            <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="login-email">Email address</Label>
                <div className="relative">
                  <Mail
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    id="login-email"
                    type="email"
                    autoComplete="email"
                    placeholder="student@college.edu"
                    className="pl-9"
                    hasError={Boolean(errors.email)}
                    {...register("email")}
                  />
                </div>
                {errors.email ? (
                  <p className="text-xs font-medium text-red-600">{errors.email.message}</p>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="login-password">Password</Label>
                  <button
                    type="button"
                    onClick={() => {
                      setResetMessage(null);
                      setResetError(null);
                      const typedEmail = getValues("email")?.trim();
                      if (typedEmail && !resetEmail.trim()) {
                        setResetEmail(typedEmail);
                      }
                      setResetModalOpen(true);
                    }}
                    className="text-xs font-medium text-indigo-600 hover:text-indigo-700"
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <Lock
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    placeholder="Enter your password"
                    className="pl-9 pr-10"
                    hasError={Boolean(errors.password)}
                    {...register("password")}
                  />
                  <button
                    type="button"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
                {errors.password ? (
                  <p className="text-xs font-medium text-red-600">{errors.password.message}</p>
                ) : null}
              </div>

              <Button type="submit" variant="accent" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? "Signing In..." : "Sign In"}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </form>

            <div className="space-y-3 border-t border-border pt-4">
              <p className="text-center text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Or continue with
              </p>
              <OAuthButtons />
            </div>

            <div className="space-y-2 border-t border-border pt-4 text-center text-sm text-muted-foreground">
              <p>
                New to PathPilot AI?{" "}
                <Link
                  to="/register"
                  className="font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  Create a student account
                </Link>
              </p>
              <p className="text-xs">
                Training &amp; Placement Officer?{" "}
                <Link
                  to="/tpo/login"
                  className="font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  Sign in via TPO Placement Portal
                </Link>
              </p>
            </div>
          </CardContent>
        </Card>
      </main>

      <Modal
        open={resetModalOpen}
        onClose={() => setResetModalOpen(false)}
        title="Reset Your Password"
        description="Enter your registered email to receive a single-use password reset link."
        footer={
          <Button type="button" variant="outline" onClick={() => setResetModalOpen(false)}>
            Close
          </Button>
        }
      >
        {resetMessage ? (
          <div className="space-y-3">
            <p className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-900 dark:border dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200">{resetMessage}</p>
            <Button asChild size="sm" variant="outline">
              <Link to="/reset-password" onClick={() => setResetModalOpen(false)}>
                Have a reset token? Enter it here
              </Link>
            </Button>
          </div>
        ) : (
          <div className="space-y-3">
            {resetError ? (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700 dark:text-red-400" aria-hidden="true" />
                <span>{resetError}</span>
              </div>
            ) : null}
            <Label htmlFor="reset-email">Account email</Label>
            <Input
              id="reset-email"
              type="email"
              value={resetEmail}
              onChange={(e) => setResetEmail(e.target.value)}
              placeholder="student@college.edu"
            />
            <Button
              type="button"
              variant="default"
              className="w-full"
              disabled={resetSubmitting || !resetEmail.trim()}
              onClick={() => void handleForgotPassword()}
            >
              {resetSubmitting ? "Sending..." : "Send Password Reset Link"}
            </Button>
            <div className="text-center">
              <Link
                to="/reset-password"
                onClick={() => setResetModalOpen(false)}
                className="text-xs font-medium text-indigo-600 hover:text-indigo-700"
              >
                Already have a reset token? Enter it here
              </Link>
            </div>
          </div>
        )}
      </Modal>

      <PublicFooter />
    </div>
  );
}
