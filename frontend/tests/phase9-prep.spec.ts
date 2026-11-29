import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("student starts recommended project, tracks portfolio milestone completion, and completes interview practice session", async ({
  page,
}) => {
  const email = `prep_e2e_${Date.now()}@example.edu`;
  const password = "StudentPass123";

  // 1. Register & verify
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Vikram Prep");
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

  // 2. Projects & Portfolio
  await page.goto("/projects");
  await page.getByLabel(/Filter by target career/i).selectOption("data-analyst");
  await expect(page.getByText(/Retail Cohort & Churn SQL Dashboard/i)).toBeVisible();

  await page.getByRole("button", { name: /Start Project/i }).first().click();
  await expect(page.getByRole("tab", { name: /My Portfolio Tracker/i })).toHaveAttribute(
    "aria-selected",
    "true"
  );

  // Save GitHub repo URL & mark project completed
  await page.getByLabel(/GitHub repository URL/i).first().fill("https://github.com/vikram/cohort");
  await page.getByRole("button", { name: /Save Repository Link/i }).first().click();
  await page.getByLabel(/Project status for/i).first().selectOption("completed");
  await expect(page.getByText("Completed", { exact: true }).first()).toBeVisible();

  // 3. Interview Prep -> answer 1 technical question -> submit session -> verify Practice History
  await page.goto("/interview-prep");
  await expect(page.getByText(/WHERE and HAVING in SQL/i)).toBeVisible();
  await page
    .getByLabel(/Your practice response/i)
    .first()
    .fill("WHERE filters rows before GROUP BY while HAVING filters aggregate groups in SQL.");
  await page.getByRole("button", { name: /Submit Practice Session/i }).click();
  await expect(page.getByText(/Practice Session Saved/i)).toBeVisible();

  await page.getByRole("tab", { name: /Practice Sessions/i }).click();
  await expect(page.getByText(/Avg Rating:/i).first()).toBeVisible();
});
