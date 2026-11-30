import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("Student can open Resume Autofill preview from Profile and Resume Analyser", async ({
  page,
}) => {
  const unique = Date.now();
  const studentEmail = `student_g_${unique}@example.edu`;
  const studentPass = "StudentPass123!";

  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Student Phase G");
  await page.getByLabel(/Email address/i).fill(studentEmail);
  await page.getByLabel(/^Password$/i).fill(studentPass);
  await page.getByLabel(/Confirm password/i).fill(studentPass);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Create Student Account/i }).click();
  await expect(page.getByText(/Account created! Verify your email/i)).toBeVisible();

  const logs = execSync("docker compose logs --tail=60 backend", {
    cwd: "..",
    encoding: "utf-8",
  });
  const escapedEmail = studentEmail.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = logs.match(
    new RegExp(`${escapedEmail}[\\s\\S]*?verify-email\\?token=([A-Za-z0-9_-]+)`)
  );
  expect(match, "Verification token should appear in backend logs").not.toBeNull();
  await page.goto(`/verify-email?token=${match![1]}`);
  await expect(page.getByText(/Email verified successfully/i)).toBeVisible();

  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(studentEmail);
  await page.getByLabel(/^Password$/i).fill(studentPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await page.goto("/profile");
  await expect(page.getByRole("button", { name: /Autofill from Resume/i })).toBeVisible();
  await page.getByRole("button", { name: /Autofill from Resume/i }).click();
  await expect(page.getByText(/Resume-Based Profile Autofill/i)).toBeVisible();
  await expect(page.getByText(/Upload Resume \(\.pdf or \.docx/i)).toBeVisible();
});
