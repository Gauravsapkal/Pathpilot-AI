import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, CheckCircle2, Eye, EyeOff, Lock, Mail } from "lucide-react";
import * as React from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";

import { DemoBanner } from "@/components/shared/DemoBanner";
import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const [showPassword, setShowPassword] = React.useState(false);
  const [previewMessage, setPreviewMessage] = React.useState<string | null>(null);
  const [resetModalOpen, setResetModalOpen] = React.useState(false);
  const [resetEmail, setResetEmail] = React.useState("");
  const [resetSent, setResetSent] = React.useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = (values: LoginFormValues) => {
    setPreviewMessage(
      `Phase 2 validation passed for ${values.email}. Server-side Argon2id + HttpOnly refresh authentication activates in Phase 3.`
    );
  };

  return (
    <div className="flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="mx-auto flex w-full max-w-lg flex-1 flex-col justify-center px-4 py-12 sm:px-6"
      >
        <div className="mb-4">
          <DemoBanner
            title="Phase 2 Auth UI Preview"
            description="Form validation runs via React Hook Form + Zod. Live login connects in Phase 3."
          />
        </div>

        <Card className="shadow-elevated">
          <CardHeader className="space-y-1.5">
            <CardTitle className="font-display text-2xl font-bold">Welcome back</CardTitle>
            <CardDescription>
              Sign in to access your career roadmap, saved jobs, and assessment results.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-5">
            {previewMessage ? (
              <div
                role="status"
                className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-900"
              >
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
                <div className="space-y-2">
                  <p>{previewMessage}</p>
                  <div className="flex flex-wrap gap-2">
                    <Button asChild size="sm" variant="default">
                      <Link to="/dashboard">Open Student Dashboard</Link>
                    </Button>
                    <Button asChild size="sm" variant="outline">
                      <Link to="/admin">Open Admin View</Link>
                    </Button>
                  </div>
                </div>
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
                      setResetSent(false);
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
                Sign In
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </form>

            <div className="border-t border-border pt-4 text-center text-sm text-muted-foreground">
              New to PathPilot AI?{" "}
              <Link to="/register" className="font-semibold text-indigo-600 hover:text-indigo-700">
                Create a student account
              </Link>
            </div>
          </CardContent>
        </Card>
      </main>

      <Modal
        open={resetModalOpen}
        onClose={() => setResetModalOpen(false)}
        title="Password Reset Preview"
        description="In Phase 3, this sends a single-use hashed reset link via Mailpit (dev) or SMTP/Resend (prod)."
        footer={
          <Button type="button" variant="outline" onClick={() => setResetModalOpen(false)}>
            Close
          </Button>
        }
      >
        {resetSent ? (
          <p className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-900">
            Preview recorded: If an account exists for <strong>{resetEmail || "that email"}</strong>,
            a reset link would be dispatched in Phase 3.
          </p>
        ) : (
          <div className="space-y-3">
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
              onClick={() => setResetSent(true)}
            >
              Simulate Reset Request
            </Button>
          </div>
        )}
      </Modal>

      <PublicFooter />
    </div>
  );
}
