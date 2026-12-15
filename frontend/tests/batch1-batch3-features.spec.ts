import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("Batch 1 & Batch 3 live flow: skill quiz badge, public portfolio, campus apply, TPO roster, and rounds", async ({
  page,
}) => {
  const unique = Date.now();
  const studentEmail = `student_b13_${unique}@college.edu`;
  const studentPass = "StudentPass123!";
  const tpoEmail = `tpo_b13_${unique}@college.edu`;
  const tpoPass = "TpoPortalPass123!";
  const adminEmail = `admin_b13_${unique}@example.edu`;
  const adminPass = "AdminPortalPass123!";
  const portfolioSlug = `kavya-${unique}`;
  const oppTitle = `Campus SDE Batch1 ${unique}`;

  // 1. Register & verify student
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Kavya B13 Student");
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
  const escaped = studentEmail.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = logs.match(new RegExp(`${escaped}[\\s\\S]*?verify-email\\?token=([A-Za-z0-9_-]+)`));
  expect(match).not.toBeNull();
  await page.goto(`/verify-email?token=${match![1]}`);
  await expect(page.getByText(/Email verified successfully/i)).toBeVisible();

  // 2. Sign in as student, update profile, claim portfolio slug, verify Python skill quiz
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(studentEmail);
  await page.getByLabel(/^Password$/i).fill(studentPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await page.goto("/profile");
  await page.getByLabel(/Institution/i).fill("PICT Pune");
  await page.getByLabel(/Branch \/ Stream/i).fill("Computer Science");
  await page.getByLabel(/Graduation year/i).fill("2027");
  await page.getByLabel(/New skill name/i).fill("Python");
  await page.getByRole("button", { name: /Add Skill/i }).click();
  await page.getByRole("button", { name: /Save Profile/i }).click();
  await expect(page.getByText(/Profile saved to PostgreSQL/i)).toBeVisible();

  await page.getByLabel(/Public portfolio slug/i).fill(portfolioSlug);
  await page.getByRole("button", { name: /Save Portfolio URL/i }).click();
  await expect(
    page.getByRole("link", { name: new RegExp(`/portfolio/${portfolioSlug}`) })
  ).toBeVisible();

  // Open Skill Verification quiz for Python directly from Profile
  await page.getByRole("button", { name: /^Verify$/i }).click();
  await expect(page.getByText(/Python Skill Verification Assessment/i)).toBeVisible();
  // Select known correct options for the 5 seeded Python questions: [1, 2, 1, 2, 0]
  const correctIndices = [1, 2, 1, 2, 0];
  const groups = page.locator("div.rounded-xl.border.bg-card\\/70");
  for (let i = 0; i < correctIndices.length; i += 1) {
    await groups.nth(i).locator('input[type="radio"]').nth(correctIndices[i]).check();
  }
  await page.getByRole("button", { name: /Submit Assessment/i }).click();
  await expect(page.getByText(/Passed! Python Verified/i)).toBeVisible();
  await page.getByRole("button", { name: /^Done$/i }).click();

  // Check public portfolio renders verified badge cleanly
  await page.goto(`/portfolio/${portfolioSlug}`);
  await expect(page.getByText("Kavya B13 Student")).toBeVisible();
  await expect(page.getByText("1 Verified Skill")).toBeVisible();

  // Sign out student
  await page.goto("/dashboard");
  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();

  // 3. Provision Admin + invite approved TPO + create portal-apply drive + round
  execSync(
    `docker compose exec -T backend python -m app.cli create-admin --email ${adminEmail} --password "${adminPass}" --role admin`,
    { cwd: "..", encoding: "utf-8" }
  );
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(adminEmail);
  await page.getByLabel(/^Password$/i).fill(adminPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/admin$/);

  await page.getByRole("tab", { name: /TPO Approvals/i }).click();
  await page.getByPlaceholder(/Officer full name/i).fill("Prof. Batch TPO");
  await page.getByPlaceholder(/Official email/i).fill(tpoEmail);
  await page.getByPlaceholder(/College \/ Institution name/i).fill("PICT Pune");
  await page.getByPlaceholder(/^Department$/i).fill("Placement Cell");
  await page.getByPlaceholder(/^Designation$/i).fill("TPO");
  await page.getByPlaceholder(/Contact number/i).fill("+91 98220 99887");
  await page.getByPlaceholder(/Temporary password/i).fill(tpoPass);
  await page.getByRole("button", { name: /Invite & Approve TPO/i }).click();
  await expect(page.getByText(tpoEmail)).toBeVisible();

  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();

  await page.goto("/tpo/login");
  await page.getByLabel(/Official institutional email/i).fill(tpoEmail);
  await page.getByLabel(/^Password$/i).fill(tpoPass);
  await page.getByRole("button", { name: /Sign In to TPO Portal/i }).click();
  await expect(page).toHaveURL(/\/tpo$/);

  await page.getByRole("button", { name: /Create Opportunity/i }).click();
  await page.getByLabel(/Opportunity Title/i).fill(oppTitle);
  await page.getByLabel(/Company Name/i).fill("NovaCloud Systems");
  await page.getByLabel(/Job Description/i).fill(
    "Campus engineering drive for final-year Python & SQL engineers."
  );
  await page.getByLabel(/Required Skills/i).fill("Python, SQL");
  await page.getByText(/Publish immediately to student portal/i).click();
  await page.getByRole("button", { name: /Publish Opportunity/i }).click();
  await expect(page.getByText(oppTitle, { exact: true }).first()).toBeVisible();

  // Add a hiring round via Manage Drive
  const oppRow = page.locator("tr", { hasText: oppTitle });
  await oppRow.getByRole("button", { name: /Manage Drive/i }).click();
  await page.getByRole("tab", { name: /Rounds & Schedule/i }).click();
  await page.getByLabel(/Round Title/i).fill("Online DSA Test");
  await page.getByRole("button", { name: /Add Round/i }).click();
  await expect(page.getByText("Online DSA Test")).toBeVisible();
  await page.getByRole("button", { name: /Close modal/i }).click();

  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();

  // 4. Student discovers drive, sees round, applies with PathPilot Profile
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(studentEmail);
  await page.getByLabel(/^Password$/i).fill(studentPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await page.goto("/jobs?scope=tpo");
  await expect(page.getByText(oppTitle, { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /Inspect & Apply/i }).first().click();
  await expect(page.getByText("Round 1: Online DSA Test")).toBeVisible();
  await page.getByRole("button", { name: /Apply with PathPilot Profile/i }).click();
  await expect(page.getByText(/Your profile snapshot has been submitted/i)).toBeVisible();
});
