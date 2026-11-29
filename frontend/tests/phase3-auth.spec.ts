import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("full student registration, email verification, login, profile persistence, and logout", async ({
  page,
}) => {
  const uniqueEmail = `e2e_${Date.now()}@example.edu`;
  const password = "StudentPass123";

  // 1. Register a student via UI
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Aarav E2E Student");
  await page.getByLabel(/Email address/i).fill(uniqueEmail);
  await page.getByLabel(/Education level/i).selectOption("undergraduate");
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByLabel(/Confirm password/i).fill(password);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Create Student Account/i }).click();

  await expect(page.getByText(/Account created! Verify your email/i)).toBeVisible();

  // 2. Read verification link from backend dev log and verify email
  const logs = execSync("docker compose logs --tail=60 backend", {
    cwd: "..",
    encoding: "utf-8",
  });
  const escapedEmail = uniqueEmail.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = logs.match(
    new RegExp(`${escapedEmail}[\\s\\S]*?verify-email\\?token=([A-Za-z0-9_-]+)`)
  );
  expect(match, "Verification token should appear in dev backend console log").not.toBeNull();
  const verifyToken = match![1];

  await page.goto(`/verify-email?token=${verifyToken}`);
  await expect(page.getByText(/Email verified successfully/i)).toBeVisible();

  // 3. Log in via UI -> redirects to Student Dashboard
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(uniqueEmail);
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByRole("button", { name: /^Sign In$/i }).click();

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByText(/Welcome, Aarav E2E Student/i)).toBeVisible();

  // 4. Update Student Profile -> persists in PostgreSQL and updates completion %
  await page.goto("/profile");
  await page.getByLabel(/Institution/i).fill("Pune Institute of Technology");
  await page.getByLabel(/Branch \/ Stream/i).fill("Computer Science");
  await page.getByLabel(/Graduation year/i).fill("2027");
  await page.getByLabel(/Location/i).fill("Pune, India");

  await page.getByLabel(/New skill name/i).fill("Python");
  await page.getByRole("button", { name: /Add Skill/i }).click();

  await page.getByLabel(/Interests/i).fill("Data Analytics, Backend");
  await page.getByLabel(/Target career roles/i).fill("Data Analyst");
  await page.getByRole("button", { name: /Save Profile/i }).click();

  await expect(page.getByText(/Profile saved to PostgreSQL/i)).toBeVisible();
  await expect(page.getByText("90% Complete", { exact: true })).toBeVisible();

  // 5. Reload page -> HttpOnly refresh cookie restores session & persisted profile
  await page.reload();
  await expect(page.getByLabel(/Institution/i)).toHaveValue("Pune Institute of Technology");
  await expect(page.getByText("90% Complete", { exact: true })).toBeVisible();

  // 6. Students cannot access Admin Portal (403 Access Restricted)
  await page.goto("/admin");
  await expect(page.getByText(/403 — Access Restricted/i)).toBeVisible();

  // 7. Sign out cleanly via Settings
  await page.goto("/settings");
  await page.getByRole("tab", { name: /Account & Sessions/i }).click();
  await page.getByRole("button", { name: /Sign Out & Revoke Session/i }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});
