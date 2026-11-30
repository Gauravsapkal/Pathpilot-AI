import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("TPO registration, email verification, RBAC isolation, and admin approval workflow", async ({
  page,
}) => {
  const unique = Date.now();
  const tpoEmail = `tpo_${unique}@college.edu`;
  const tpoPass = "TpoPortalPass123!";
  const adminEmail = `admin_tpo_${unique}@example.edu`;
  const adminPass = "AdminPortalPass123!";

  // Provision an admin account for approving the TPO
  execSync(
    `docker compose exec -T backend python -m app.cli create-admin --email ${adminEmail} --password "${adminPass}" --role admin`,
    { cwd: "..", encoding: "utf-8" }
  );

  // 1. Register TPO via dedicated /tpo/register UI
  await page.goto("/tpo/register");
  await page.getByLabel(/Full name/i).fill("Dr. Sneha Joshi");
  await page.getByLabel(/Official institutional email/i).fill(tpoEmail);
  await page.getByLabel(/College \/ Institution name/i).fill("VJTI Mumbai");
  await page.getByLabel(/^Department$/i).fill("Training & Placement Office");
  await page.getByLabel(/^Designation$/i).fill("Placement Officer");
  await page.getByLabel(/Contact number/i).fill("+91 98200 12345");
  await page.getByLabel(/^Password$/i).fill(tpoPass);
  await page.getByLabel(/Confirm password/i).fill(tpoPass);
  await page.getByRole("button", { name: /Create TPO Account/i }).click();

  await expect(page.getByText(/Verify your official email/i)).toBeVisible();

  // Extract verification token from backend logs
  const logs = execSync("docker compose logs --tail=60 backend", {
    cwd: "..",
    encoding: "utf-8",
  });
  const escaped = tpoEmail.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = logs.match(new RegExp(`${escaped}[\\s\\S]*?verify-email\\?token=([A-Za-z0-9_-]+)`));
  expect(match).not.toBeNull();

  await page.goto(`/verify-email?token=${match![1]}`);
  await expect(page.getByText(/Email verified successfully/i)).toBeVisible();

  // 2. Log in via dedicated /tpo/login portal -> lands on /tpo with Pending approval banner
  await page.goto("/tpo/login");
  await page.getByLabel(/Official institutional email/i).fill(tpoEmail);
  await page.getByLabel(/^Password$/i).fill(tpoPass);
  await page.getByRole("button", { name: /Sign In to TPO Portal/i }).click();
  await expect(page).toHaveURL(/\/tpo$/);
  await expect(page.getByText(/Pending Administrator Approval/i)).toBeVisible();

  // TPO must be blocked from Admin Portal
  await page.goto("/admin");
  await expect(page.getByText(/403 — Access Restricted/i)).toBeVisible();

  // Sign out cleanly before Admin logs in
  await page.goto("/tpo");
  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();
  await expect(page).toHaveURL(/\/login$/);

  // 3. Admin signs in, navigates to TPO Approvals tab, and approves the TPO
  await page.getByLabel(/Email address/i).fill(adminEmail);
  await page.getByLabel(/^Password$/i).fill(adminPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/admin$/);

  await page.getByRole("tab", { name: /TPO Approvals/i }).click();
  await expect(page.getByText(tpoEmail)).toBeVisible();
  const row = page.locator("tr", { hasText: tpoEmail });
  await row.getByRole("button", { name: /^Approve$/i }).click();
  await expect(row.getByText(/^approved$/i)).toBeVisible();

  // Admin signs out
  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();

  // 4. Approved TPO signs back in and sees Approved banner + updates profile
  await page.goto("/tpo/login");
  await page.getByLabel(/Official institutional email/i).fill(tpoEmail);
  await page.getByLabel(/^Password$/i).fill(tpoPass);
  await page.getByRole("button", { name: /Sign In to TPO Portal/i }).click();
  await expect(page).toHaveURL(/\/tpo$/);
  await expect(page.getByText(/Institutional TPO Account Approved/i)).toBeVisible();

  await page.getByLabel(/^Designation$/i).fill("Head of Placements");
  await page.getByRole("button", { name: /Save Institutional Profile/i }).click();
  await expect(page.getByText(/TPO profile updated cleanly/i)).toBeVisible();
});
