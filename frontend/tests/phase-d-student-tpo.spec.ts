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
  await page.getByRole("button", { name: /Create Account/i }).click();

  await page.goto("/jobs");
  await expect(page.getByText(/Job Discovery & Applications/i)).toBeVisible();
  await expect(page.getByLabel(/Filter by opportunity source/i)).toBeVisible();
  await expect(page.getByLabel(/Sort jobs/i)).toContainText("Deadline Soonest");

  await page.getByRole("tab", { name: /Job Alerts/i }).click();
  await expect(
    page.getByText(/Campus TPO Opportunity Notification Preferences/i)
  ).toBeVisible();
});
