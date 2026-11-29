import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("verified student generates deterministic recommendations, inspects explanations, and submits feedback", async ({
  page,
}) => {
  const email = `rec_e2e_${Date.now()}@example.edu`;
  const password = "StudentPass123";

  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Kavya Data");
  await page.getByLabel(/Email address/i).fill(email);
  await page.getByLabel(/Education level/i).selectOption("undergraduate");
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByLabel(/Confirm password/i).fill(password);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Create Student Account/i }).click();
  await expect(page.getByText(/Account created! Verify your email/i)).toBeVisible();

  const logs = execSync("docker compose logs --tail=60 backend", {
    cwd: "..",
    encoding: "utf-8",
  });
  const escaped = email.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = logs.match(new RegExp(`${escaped}[\\s\\S]*?verify-email\\?token=([A-Za-z0-9_-]+)`));
  expect(match).not.toBeNull();

  await page.goto(`/verify-email?token=${match![1]}`);
  await expect(page.getByText(/Email verified successfully/i)).toBeVisible();

  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(email);
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  // Add Data Analytics skills to student profile
  await page.goto("/profile");
  for (const skillName of ["SQL", "Excel", "Python", "Pandas"]) {
    await page.getByLabel(/New skill name/i).fill(skillName);
    await page.getByRole("button", { name: /Add Skill/i }).click();
  }
  await page.getByLabel(/Interests/i).fill("Data Analytics, Statistics");
  await page.getByRole("button", { name: /Save Profile/i }).click();
  await expect(page.getByText(/Profile saved to PostgreSQL/i)).toBeVisible();

  // Generate recommendations on /careers
  await page.goto("/careers");
  await page.getByRole("button", { name: /Generate Recommendations/i }).click();
  await expect(page.getByText(/#1 · /i).first()).toBeVisible();

  // Inspect top career modal & submit 5/5 feedback
  await page.getByRole("button", { name: /Inspect Track/i }).first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByText(/Explainable Match Breakdown/i)).toBeVisible();
  await page.getByRole("button", { name: /Rate 5 out of 5/i }).click();
  await expect(page.getByText(/Saved 5\/5 rating/i)).toBeVisible();
  await page.keyboard.press("Escape");

  // Confirm live recommendations appear on Student Dashboard
  await page.goto("/dashboard");
  await expect(page.getByText(/Your Career Recommendations/i)).toBeVisible();
  await expect(page.getByText(/Deterministic score:/i)).toBeVisible();
});
