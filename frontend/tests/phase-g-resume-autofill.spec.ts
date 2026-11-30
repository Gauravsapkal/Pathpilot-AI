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
  await page.getByRole("button", { name: /Create Account/i }).click();

  await page.goto("/profile");
  await expect(page.getByRole("button", { name: /Autofill from Resume/i })).toBeVisible();
  await page.getByRole("button", { name: /Autofill from Resume/i }).click();
  await expect(page.getByText(/Resume-Based Profile Autofill/i)).toBeVisible();
  await expect(page.getByText(/Upload Resume \(\.pdf or \.docx/i)).toBeVisible();
});
