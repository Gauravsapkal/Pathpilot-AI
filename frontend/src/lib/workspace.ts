import type { UserRole } from "@/lib/auth";

export type WorkspaceMode = "student" | "tpo" | "admin";

export function resolveWorkspaceMode(role?: UserRole | null): WorkspaceMode {
  if (role === "admin" || role === "super_admin") return "admin";
  if (role === "tpo") return "tpo";
  return "student";
}
