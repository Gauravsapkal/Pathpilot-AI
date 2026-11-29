import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("student compares skill gaps, generates roadmap, completes tasks, and progress persists after re-login", async ({
  page,
}) => {
  const email = `roadmap_e2e_${Date.now()}@example.edu`;
  const password = "StudentPass123";

  // Register & verify
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Rohan Roadmap");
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

  // Add SQL (intermediate) and Excel (beginner)
  await page.goto("/profile");
  await page.getByLabel(/New skill name/i).fill("SQL");
  await page.getByLabel(/New skill proficiency/i).selectOption("intermediate");
  await page.getByRole("button", { name: /Add Skill/i }).click();

  await page.getByLabel(/New skill name/i).fill("Excel");
  await page.getByLabel(/New skill proficiency/i).selectOption("beginner");
  await page.getByRole("button", { name: /Add Skill/i }).click();

  await page.getByRole("button", { name: /Save Profile/i }).click();
  await expect(page.getByText(/Profile saved to PostgreSQL/i)).toBeVisible();

  // Inspect Skill Gaps (Data Analyst + Python Developer default comparison)
  await page.goto("/skill-gaps");
  await expect(page.getByText("Data Analyst").first()).toBeVisible();
  await expect(page.getByText("Matched").first()).toBeVisible();
  await expect(page.getByText("Developing").first()).toBeVisible();
  await expect(page.getByText("Missing").first()).toBeVisible();

  // Generate Roadmap for Data Analyst
  await page.getByRole("link", { name: /Generate Roadmap/i }).first().click();
  await expect(page).toHaveURL(/\/roadmap\?career=data-analyst$/);

  await page.getByLabel(/Study hours \/ week/i).fill("12");
  await page.getByRole("button", { name: /^Generate Roadmap$/i }).click();
  await expect(page.getByText(/Data Analyst Preparation Roadmap/i)).toBeVisible();

  // Complete first task -> completion % increases
  const firstCheckbox = page.getByRole("checkbox").first();
  await firstCheckbox.check();
  await expect(firstCheckbox).toBeChecked();
  await expect(page.getByText(/0% Complete/i)).toBeHidden();

  // Log out and log back in -> verify roadmap & dashboard progress persist
  await page.goto("/settings");
  await page.getByRole("tab", { name: /Account & Sessions/i }).click();
  await page.getByRole("button", { name: /Sign Out & Revoke Session/i }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.getByLabel(/Email address/i).fill(email);
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await expect(page.getByText(/1 of \d+ tasks completed/i)).toBeVisible();
  await expect(page.getByText(/Added at intermediate/i)).toBeVisible();

  await page.goto("/roadmap");
  await expect(page.getByRole("checkbox").first()).toBeChecked();
});
