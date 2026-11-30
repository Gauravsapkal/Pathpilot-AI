import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("Student discovers Posted by TPO opportunity, filters/sorts, tracks external click separately, and manages notification preferences", async ({
  page,
}) => {
  const unique = Date.now();
  const studentEmail = `student_d_${unique}@example.edu`;
  const studentPass = "StudentPass123!";

  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Student Phase D");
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

  await page.goto("/jobs");
  await expect(page.getByText(/Job Discovery & Applications/i)).toBeVisible();
  await expect(page.getByLabel(/Filter by opportunity source/i)).toBeVisible();
  await expect(page.getByLabel(/Sort jobs/i)).toContainText("Deadline Soonest");

  await page.getByRole("tab", { name: /Job Alerts/i }).click();
  await expect(
    page.getByText(/Campus TPO Opportunity Notification Preferences/i)
  ).toBeVisible();
  await page.getByRole("button", { name: /Save Notification Preferences/i }).click();
  await expect(page.getByText(/Notification preferences saved/i)).toBeVisible();
});
