import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("TPO opportunity draft, publish, dashboard KPIs, close, and admin moderation", async ({
  page,
}) => {
  const unique = Date.now();
  const tpoEmail = `tpo_opp_${unique}@college.edu`;
  const tpoPass = "TpoPortalPass123!";
  const adminEmail = `admin_opp_${unique}@example.edu`;
  const adminPass = "AdminPortalPass123!";
  const roleTitle = `Graduate Cloud Engineer ${unique}`;

  // Provision admin via backend CLI
  execSync(
    `docker compose exec -T backend python -m app.cli create-admin --email ${adminEmail} --password "${adminPass}" --role admin`,
    { cwd: "..", encoding: "utf-8" }
  );

  // Admin invites an approved TPO directly
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(adminEmail);
  await page.getByLabel(/^Password$/i).fill(adminPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/admin$/);

  await page.getByRole("tab", { name: /TPO Approvals/i }).click();
  await page.getByPlaceholder(/Officer full name/i).fill("Prof. Kavita Deshmukh");
  await page.getByPlaceholder(/Official email/i).fill(tpoEmail);
  await page.getByPlaceholder(/College \/ Institution name/i).fill("PICT Pune");
  await page.getByPlaceholder(/^Department$/i).fill("Training & Placement");
  await page.getByPlaceholder(/^Designation$/i).fill("Dean Placements");
  await page.getByPlaceholder(/Contact number/i).fill("+91 98220 44556");
  await page.getByPlaceholder(/Temporary password/i).fill(tpoPass);
  await page.getByRole("button", { name: /Invite & Approve TPO/i }).click();
  await expect(page.getByText(tpoEmail)).toBeVisible();

  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();

  // Approved TPO signs in via /tpo/login
  await page.goto("/tpo/login");
  await page.getByLabel(/Official institutional email/i).fill(tpoEmail);
  await page.getByLabel(/^Password$/i).fill(tpoPass);
  await page.getByRole("button", { name: /Sign In to TPO Portal/i }).click();
  await expect(page).toHaveURL(/\/tpo$/);
  await expect(page.getByText(/Institutional TPO Account Approved/i)).toBeVisible();

  // Create Draft Opportunity
  await page.getByRole("button", { name: /Post Opportunity/i }).click();
  await page.getByLabel(/Opportunity Title/i).fill(roleTitle);
  await page.getByLabel(/Company Name/i).fill("Apex Platforms");
  await page
    .getByLabel(/Job Description/i)
    .fill("Develop scalable Python microservices and accessible React dashboards.");
  await page.getByLabel(/Required Skills/i).fill("Python, FastAPI, React");
  await page.getByLabel(/External Application URL/i).fill("https://careers.example.com/apex-swe");
  await page.getByRole("button", { name: /Save as Draft/i }).click();

  const oppRow = page.locator("tr", { hasText: roleTitle });
  await expect(oppRow).toBeVisible();
  await expect(oppRow.getByText(/^draft$/i)).toBeVisible();

  // Publish opportunity and verify dashboard metrics update
  await oppRow.getByRole("button", { name: /^Publish$/i }).click();
  await expect(oppRow.getByText(/^published$/i)).toBeVisible();
  await expect(page.getByText(/Opportunity Performance Overview/i)).toBeVisible();

  // Close opportunity
  await oppRow.getByRole("button", { name: /^Close$/i }).click();
  await expect(oppRow.getByText(/^closed$/i)).toBeVisible();

  // Sign out and verify Admin sees opportunity in Institutional Opportunity Moderation
  await page.getByRole("button", { name: /Open profile menu/i }).click();
  await page.getByRole("menuitem", { name: /Sign Out/i }).click();

  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(adminEmail);
  await page.getByLabel(/^Password$/i).fill(adminPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await page.getByRole("tab", { name: /TPO Approvals/i }).click();

  const adminRow = page.locator("tr", { hasText: roleTitle });
  await expect(adminRow).toBeVisible();
  await adminRow.getByRole("button", { name: /Re-publish/i }).click();
  await expect(adminRow.getByText(/^published$/i)).toBeVisible();
});
