import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, CheckCircle2, ShieldCheck } from "lucide-react";
import * as React from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";

import { OAuthButtons } from "@/components/shared/OAuthButtons";
import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const registerSchema = z
  .object({
    fullName: z.string().min(2, "Full name must be at least 2 characters"),
    email: z.string().email("Enter a valid email address"),
    educationLevel: z.enum([
      "class_10",
      "class_12",
      "diploma",
      "undergraduate",
      "postgraduate",
      "graduate_fresher",
    ]),
    password: z
      .string()
      .min(10, "Password must be at least 10 characters")
      .regex(/[A-Z]/, "Include at least one uppercase letter")
      .regex(/[0-9]/, "Include at least one number"),
    confirmPassword: z.string(),
    ageConfirmed: z.boolean().refine((val) => val === true, {
      message: "You must confirm you are at least 13 years old",
    }),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type RegisterFormValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const [registeredEmail, setRegisteredEmail] = React.useState<string | null>(null);
  const [serverError, setServerError] = React.useState<string | null>(null);
  const { registerAccount } = useAuth();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      educationLevel: "undergraduate",
      ageConfirmed: false,
    },
  });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError(null);
    try {
      const user = await registerAccount({
        full_name: values.fullName,
        email: values.email,
        education_level: values.educationLevel,
        password: values.password,
        age_confirmed: values.ageConfirmed,
      });
      setRegisteredEmail(user.email);
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Registration failed. Please try again.");
      }
    }
  };

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center px-4 py-10 sm:px-6"
      >
        <Card className="shadow-elevated">
          <CardHeader>
            <CardTitle className="font-display text-2xl font-bold">
              Create your student account
            </CardTitle>
            <CardDescription>
              Private profile by default · Email verification required before full workspace access.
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

            {registeredEmail ? (
              <div
                role="status"
                className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-950 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-100"
              >
                <div className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700 dark:text-emerald-400" />
                  <div>
                    <p className="font-semibold">Account created! Verify your email to continue.</p>
                    <p className="mt-1 text-emerald-900 dark:text-emerald-200">
                      A verification link has been dispatched to <strong>{registeredEmail}</strong>{" "}
                      (check backend console logs in local dev mode).
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button asChild size="sm" variant="default">
                    <Link to={`/verify-email?email=${encodeURIComponent(registeredEmail)}`}>
                      Go to Email Verification
                    </Link>
                  </Button>
                  <Button asChild size="sm" variant="outline">
                    <Link to="/login">Sign In</Link>
                  </Button>
                </div>
              </div>
            ) : null}

            <div className="space-y-2.5 border-b border-border pb-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Quick Sign-Up with Verified Account
              </p>
              <OAuthButtons />
            </div>

            <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="reg-name">Full name</Label>
                <Input
                  id="reg-name"
                  placeholder="Aarav Sharma"
                  hasError={Boolean(errors.fullName)}
                  {...register("fullName")}
                />
                {errors.fullName ? (
                  <p className="text-xs font-medium text-red-600">{errors.fullName.message}</p>
                ) : null}
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="reg-email">Email address</Label>
                  <Input
                    id="reg-email"
                    type="email"
                    placeholder="aarav@college.edu"
                    hasError={Boolean(errors.email)}
                    {...register("email")}
                  />
                  {errors.email ? (
                    <p className="text-xs font-medium text-red-600">{errors.email.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-edu">Education level</Label>
                  <Select
                    id="reg-edu"
                    hasError={Boolean(errors.educationLevel)}
                    {...register("educationLevel")}
                  >
                    <option value="class_10">School (Class 10)</option>
                    <option value="class_12">School (Class 12)</option>
                    <option value="diploma">Diploma</option>
                    <option value="undergraduate">Undergraduate</option>
                    <option value="postgraduate">Postgraduate</option>
                    <option value="graduate_fresher">Graduate / Fresher</option>
                  </Select>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="reg-password">Password</Label>
                  <Input
                    id="reg-password"
                    type="password"
                    placeholder="Min 10 chars, 1 uppercase, 1 digit"
                    hasError={Boolean(errors.password)}
                    {...register("password")}
                  />
                  {errors.password ? (
                    <p className="text-xs font-medium text-red-600">{errors.password.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-confirm">Confirm password</Label>
                  <Input
                    id="reg-confirm"
                    type="password"
                    placeholder="Re-enter password"
                    hasError={Boolean(errors.confirmPassword)}
                    {...register("confirmPassword")}
                  />
                  {errors.confirmPassword ? (
                    <p className="text-xs font-medium text-red-600">
                      {errors.confirmPassword.message}
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="rounded-xl border border-border bg-muted/35 p-3.5">
                <label className="flex cursor-pointer items-start gap-2.5 text-sm">
                  <Checkbox className="mt-0.5" {...register("ageConfirmed")} />
                  <span className="text-muted-foreground">
                    I confirm I am at least <strong className="text-foreground">13 years old</strong>{" "}
                    and understand my profile remains private by default.
                  </span>
                </label>
                {errors.ageConfirmed ? (
                  <p className="mt-1.5 text-xs font-medium text-red-600">
                    {errors.ageConfirmed.message}
                  </p>
                ) : null}
              </div>

              <Button type="submit" variant="accent" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? "Creating Account..." : "Create Student Account"}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </form>

            <div className="space-y-2 border-t border-border pt-4 text-xs text-muted-foreground">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                  Argon2id password protection
                </span>
                <Link to="/login" className="font-semibold text-indigo-600 hover:text-indigo-700">
                  Already registered? Sign in
                </Link>
              </div>
              <p className="text-center">
                Representing a College Placement Cell?{" "}
                <Link
                  to="/tpo/register"
                  className="font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  Register as TPO
                </Link>
              </p>
            </div>
          </CardContent>
        </Card>
      </main>

      <PublicFooter />
    </div>
  );
}
