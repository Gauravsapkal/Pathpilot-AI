import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("student can save, resume across reload, submit assessment, and inspect deterministic results", async ({
  page,
}) => {
  const email = `assess_e2e_${Date.now()}@example.edu`;
  const password = "StudentPass123";

  // Register & verify
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Priya Assessment");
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

  // Open Career Assessment
  await page.goto("/assessment");
  await expect(page.getByText(/Question 1 of 10/i)).toBeVisible();

  // Q1: single_choice
  await page.getByRole("radio").nth(1).click();
  await page.getByRole("button", { name: /Save & Next/i }).click();
  await expect(page.getByText(/Question 2 of 10/i)).toBeVisible();

  // Q2: multi_select
  await page.getByRole("checkbox").nth(1).click();
  await page.getByRole("checkbox").nth(2).click();
  await page.getByRole("button", { name: /Save & Next/i }).click();
  await expect(page.getByText(/Question 3 of 10/i)).toBeVisible();

  // Save & Resume Later on Q3 -> reload page -> resumes at Q3 with 2 answers saved
  await page.getByRole("button", { name: "5" }).click();
  await page.getByRole("button", { name: /Save & Resume Later/i }).click();
  await expect(page.getByText(/Progress saved to PostgreSQL/i)).toBeVisible();

  await page.reload();
  await expect(page.getByText(/Question 3 of 10/i)).toBeVisible();
  await expect(page.getByText(/3 of 10 answered/i)).toBeVisible();

  // Finish Q3..Q8 (rating_scale) and Q9..Q10 (single_choice)
  await page.getByRole("button", { name: /Save & Next/i }).click();
  for (let step = 4; step <= 8; step += 1) {
    await expect(page.getByText(new RegExp(`Question ${step} of 10`, "i"))).toBeVisible();
    await page.getByRole("button", { name: "4" }).click();
    await page.getByRole("button", { name: /Save & Next/i }).click();
  }

  // Q9
  await expect(page.getByText(/Question 9 of 10/i)).toBeVisible();
  await page.getByRole("radio").first().click();
  await page.getByRole("button", { name: /Save & Next/i }).click();

  // Q10
  await expect(page.getByText(/Question 10 of 10/i)).toBeVisible();
  await page.getByRole("radio").nth(1).click();
  await page.getByRole("button", { name: /Submit Assessment/i }).click();

  // Verify Results & History view
  await expect(page.getByText(/Assessment submitted and scored deterministically/i)).toBeVisible();
  await expect(page.getByText(/Interest & Aptitude Breakdown/i)).toBeVisible();
  await expect(page.getByText(/Learning & Goal Summary/i)).toBeVisible();
});
