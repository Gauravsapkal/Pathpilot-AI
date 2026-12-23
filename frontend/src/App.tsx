import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { RequireAuth, RequireRole, RequireVerified } from "@/components/shared/RouteGuards";
import { AuthProvider } from "@/lib/auth";
import { RealtimeProvider } from "@/lib/realtime";
import { ThemeProvider } from "@/lib/theme";
import { AdminDashboardPage } from "@/pages/AdminDashboardPage";
import { AssessmentPage } from "@/pages/AssessmentPage";
import { AssistantPage } from "@/pages/AssistantPage";
import { CareersPage } from "@/pages/CareersPage";
import { InterviewPrepPage } from "@/pages/InterviewPrepPage";
import { JobsPage } from "@/pages/JobsPage";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { OAuthCallbackPage } from "@/pages/OAuthCallbackPage";
import { OAuthMobileHandoffPage } from "@/pages/OAuthMobileHandoffPage";
import { PortfolioPage } from "@/pages/PortfolioPage";
import { ProfilePage } from "@/pages/ProfilePage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { ResumePage } from "@/pages/ResumePage";
import { RoadmapPage } from "@/pages/RoadmapPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SkillGapsPage } from "@/pages/SkillGapsPage";
import { StudentDashboardPage } from "@/pages/StudentDashboardPage";
import { TpoDashboardPage } from "@/pages/TpoDashboardPage";
import { TpoLoginPage } from "@/pages/TpoLoginPage";
import { TpoRegisterPage } from "@/pages/TpoRegisterPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <RealtimeProvider>
            <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/tpo/login" element={<TpoLoginPage />} />
            <Route path="/tpo/register" element={<TpoRegisterPage />} />
            <Route path="/verify-email" element={<VerifyEmailPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route path="/auth/oauth/callback" element={<OAuthCallbackPage />} />
            <Route path="/auth/oauth/mobile-handoff" element={<OAuthMobileHandoffPage />} />
            <Route path="/careers" element={<CareersPage />} />
            <Route path="/jobs" element={<JobsPage />} />
            <Route path="/portfolio/:slug" element={<PortfolioPage />} />

            <Route
              path="/dashboard"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <StudentDashboardPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/profile"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <ProfilePage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/assessment"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <AssessmentPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/skill-gaps"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <SkillGapsPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/roadmap"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <RoadmapPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/assistant"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <AssistantPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/resume"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <ResumePage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/projects"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <ProjectsPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/interview-prep"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["student", "admin", "super_admin"]}>
                      <InterviewPrepPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/settings"
              element={
                <RequireAuth>
                  <SettingsPage />
                </RequireAuth>
              }
            />
            <Route
              path="/tpo"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["tpo"]}>
                      <TpoDashboardPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />
            <Route
              path="/admin"
              element={
                <RequireAuth>
                  <RequireVerified>
                    <RequireRole allowedRoles={["admin", "super_admin"]}>
                      <AdminDashboardPage />
                    </RequireRole>
                  </RequireVerified>
                </RequireAuth>
              }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          </BrowserRouter>
        </RealtimeProvider>
      </AuthProvider>
    </QueryClientProvider>
    </ThemeProvider>
  );
}

export default App;
