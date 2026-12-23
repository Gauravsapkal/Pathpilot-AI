import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, Eye, EyeOff, KeyRound } from "lucide-react";
import * as React from "react";
import { useForm } from "react-hook-form";
import { Link, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, apiRequest } from "@/lib/api";

const resetSchema = z.object({
  token: z.string().min(16, "Enter the password reset token"),
  newPassword: z
    .string()
    .min(10, "Password must be at least 10 characters")
    .regex(/[A-Z]/, "Include at least one uppercase letter")
    .regex(/[0-9]/, "Include at least one number"),
});

type ResetFormValues = z.infer<typeof resetSchema>;

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const [doneMessage, setDoneMessage] = React.useState<string | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);
  const [showPassword, setShowPassword] = React.useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<ResetFormValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: {
      token: searchParams.get("token") ?? "",
      newPassword: "",
    },
  });

  React.useEffect(() => {
    const queryToken = searchParams.get("token");
    if (queryToken) {
      setValue("token", queryToken);
    }
  }, [searchParams, setValue]);

  const onSubmit = async (values: ResetFormValues) => {
    setErrorMessage(null);
    try {
      const res = await apiRequest<{ message: string }>("/auth/reset-password", {
        method: "POST",
        skipAuthRefresh: true,
        body: JSON.stringify({
          token: values.token.trim(),
          new_password: values.newPassword,
        }),
      });
      setDoneMessage(res.data.message);
    } catch (err) {
      setErrorMessage(err instanceof ApiError ? err.message : "Failed to reset password.");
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
              <KeyRound className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle className="font-display text-2xl font-bold">Set a new password</CardTitle>
            <CardDescription>
              Updating your password automatically revokes all existing active sessions.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {doneMessage ? (
              <div
                role="status"
                className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-950 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
              >
                <div className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-400" />
                  <span>{doneMessage}</span>
                </div>
                <Button asChild size="sm">
                  <Link to="/login">Sign In with New Password</Link>
                </Button>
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

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="rp-token">Reset token</Label>
                <Input id="rp-token" hasError={Boolean(errors.token)} {...register("token")} />
                {errors.token ? (
                  <p className="text-xs text-red-600">{errors.token.message}</p>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="rp-pass">New password</Label>
                <div className="relative">
                  <Input
                    id="rp-pass"
                    type={showPassword ? "text" : "password"}
                    className="pr-10"
                    hasError={Boolean(errors.newPassword)}
                    {...register("newPassword")}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute inset-y-0 right-0 flex items-center px-3 text-muted-foreground hover:text-foreground"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.newPassword ? (
                  <p className="text-xs text-red-600">{errors.newPassword.message}</p>
                ) : null}
              </div>

              <Button type="submit" variant="accent" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? "Updating..." : "Update Password"}
              </Button>

              <p className="text-center text-xs text-muted-foreground">
                Remembered your password?{" "}
                <Link to="/login" className="font-semibold text-indigo-600 hover:text-indigo-700">
                  Back to Sign In
                </Link>
              </p>
            </form>
          </CardContent>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
