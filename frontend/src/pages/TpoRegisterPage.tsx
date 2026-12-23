import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, Building2, CheckCircle2, ShieldCheck } from "lucide-react";
import * as React from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { z } from "zod";

import { PublicFooter, PublicNavbar } from "@/components/shared/PublicNav";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const tpoRegisterSchema = z
  .object({
    fullName: z.string().min(2, "Full name must be at least 2 characters"),
    officialEmail: z.string().email("Enter a valid official institutional email"),
    institutionName: z.string().min(2, "College or institution name is required"),
    department: z.string().min(2, "Department or placement cell name is required"),
    designation: z.string().min(2, "Designation is required"),
    contactNumber: z
      .string()
      .min(7, "Enter a valid contact number")
      .max(30, "Contact number is too long"),
    password: z
      .string()
      .min(10, "Password must be at least 10 characters")
      .regex(/[A-Z]/, "Include at least one uppercase letter")
      .regex(/[0-9]/, "Include at least one number"),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type TpoRegisterValues = z.infer<typeof tpoRegisterSchema>;

export function TpoRegisterPage() {
  const [registeredEmail, setRegisteredEmail] = React.useState<string | null>(null);
  const [serverError, setServerError] = React.useState<string | null>(null);
  const { registerTpo } = useAuth();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<TpoRegisterValues>({
    resolver: zodResolver(tpoRegisterSchema),
  });

  const onSubmit = async (values: TpoRegisterValues) => {
    setServerError(null);
    try {
      const user = await registerTpo({
        full_name: values.fullName,
        official_email: values.officialEmail,
        institution_name: values.institutionName,
        department: values.department,
        designation: values.designation,
        contact_number: values.contactNumber,
        password: values.password,
      });
      setRegisteredEmail(user.email);
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : "TPO registration failed. Please try again."
      );
    }
  };

  if (registeredEmail) {
    return (
      <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
        <PublicNavbar />
        <main
          id="main-content"
          className="mx-auto flex w-full max-w-lg flex-1 flex-col justify-center px-4 py-12"
        >
          <Card className="shadow-elevated">
            <CardHeader>
              <div className="mb-2 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300">
                <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
              </div>
              <CardTitle className="font-display text-2xl font-bold">
                Verify your official email
              </CardTitle>
              <CardDescription>
                We sent a verification link to <strong>{registeredEmail}</strong>. After verifying
                your email, an Administrator will review and approve your institutional TPO account
                before you can publish opportunities.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Button asChild variant="accent" className="w-full">
                <Link to={`/verify-email?email=${encodeURIComponent(registeredEmail)}`}>
                  Enter Verification Token
                </Link>
              </Button>
              <Button asChild variant="outline" className="w-full">
                <Link to="/tpo/login">Continue to TPO Sign In</Link>
              </Button>
            </CardContent>
          </Card>
        </main>
        <PublicFooter />
      </div>
    );
  }

  return (
    <div className="app-mesh-bg flex min-h-screen flex-col bg-background">
      <PublicNavbar />

      <main
        id="main-content"
        className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center px-4 py-10 sm:px-6"
      >
        <Card className="shadow-elevated">
          <CardHeader>
            <div className="mb-2 flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700 dark:bg-indigo-500/20 dark:text-cyan-300">
              <Building2 className="h-5 w-5" aria-hidden="true" />
            </div>
            <CardTitle className="font-display text-2xl font-bold">
              Register Institutional TPO Account
            </CardTitle>
            <CardDescription>
              Create your Training &amp; Placement Officer account. Email verification and admin
              approval are required before publishing campus opportunities.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-5">
            {serverError ? (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600 dark:text-red-400" aria-hidden="true" />
                <span>{serverError}</span>
              </div>
            ) : null}

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-name">Full name</Label>
                  <Input
                    id="tpo-reg-name"
                    placeholder="Dr. Meera Kulkarni"
                    hasError={Boolean(errors.fullName)}
                    {...register("fullName")}
                  />
                  {errors.fullName ? (
                    <p className="text-xs font-medium text-red-600">{errors.fullName.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-email">Official institutional email</Label>
                  <Input
                    id="tpo-reg-email"
                    type="email"
                    placeholder="tpo@college.edu"
                    hasError={Boolean(errors.officialEmail)}
                    {...register("officialEmail")}
                  />
                  {errors.officialEmail ? (
                    <p className="text-xs font-medium text-red-600">
                      {errors.officialEmail.message}
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-institution">College / Institution name</Label>
                  <Input
                    id="tpo-reg-institution"
                    placeholder="COEP Technological University"
                    hasError={Boolean(errors.institutionName)}
                    {...register("institutionName")}
                  />
                  {errors.institutionName ? (
                    <p className="text-xs font-medium text-red-600">
                      {errors.institutionName.message}
                    </p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-department">Department</Label>
                  <Input
                    id="tpo-reg-department"
                    placeholder="Training & Placement Cell"
                    hasError={Boolean(errors.department)}
                    {...register("department")}
                  />
                  {errors.department ? (
                    <p className="text-xs font-medium text-red-600">{errors.department.message}</p>
                  ) : null}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-designation">Designation</Label>
                  <Input
                    id="tpo-reg-designation"
                    placeholder="Chief Placement Officer"
                    hasError={Boolean(errors.designation)}
                    {...register("designation")}
                  />
                  {errors.designation ? (
                    <p className="text-xs font-medium text-red-600">{errors.designation.message}</p>
                  ) : null}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-contact">Contact number</Label>
                  <Input
                    id="tpo-reg-contact"
                    placeholder="+91 98220 11223"
                    hasError={Boolean(errors.contactNumber)}
                    {...register("contactNumber")}
                  />
                  {errors.contactNumber ? (
                    <p className="text-xs font-medium text-red-600">
                      {errors.contactNumber.message}
                    </p>
                  ) : null}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="tpo-reg-password">Password</Label>
                  <Input
                    id="tpo-reg-password"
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
                  <Label htmlFor="tpo-reg-confirm">Confirm password</Label>
                  <Input
                    id="tpo-reg-confirm"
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

              <Button type="submit" variant="accent" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? "Submitting Registration..." : "Create TPO Account"}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </form>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                Admin verification required before publishing
              </span>
              <Link to="/tpo/login" className="font-semibold text-indigo-600 hover:text-indigo-700">
                Already registered? TPO Sign In
              </Link>
            </div>
          </CardContent>
        </Card>
      </main>

      <PublicFooter />
    </div>
  );
}
