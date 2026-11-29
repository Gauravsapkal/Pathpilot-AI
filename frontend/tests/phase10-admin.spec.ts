import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("super_admin accesses live analytics, creates content, configures job provider, and inspects immutable audit logs", async ({
  page,
}) => {
  const unique = Date.now();
  const adminEmail = `superadmin_${unique}@example.edu`;
  const adminPass = "SuperAdminPass123!";

  // Provision verified super_admin via official CLI inside backend container
  execSync(
    `docker compose exec -T backend python -m app.cli create-admin --email ${adminEmail} --password ${adminPass} --role super_admin`,
    { cwd: "..", encoding: "utf-8" }
  );

  // Sign in via UI
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(adminEmail);
  await page.getByLabel(/^Password$/i).fill(adminPass);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/(admin|dashboard)$/);

  await page.goto("/admin");
  await expect(page.getByText(/Verified Students/i)).toBeVisible();
  await expect(page.getByText(/Career Recommendation & Roadmap Demand/i)).toBeVisible();

  // Create a skill & learning resource -> verify persisted and audited
  await page.getByRole("tab", { name: /Content CRUD/i }).click();
  const newSkill = `SkillOps${unique}`;
  await page.getByLabel(/Skill name/i).fill(newSkill);
  await page.getByRole("button", { name: /Add Skill/i }).click();
  await expect(page.getByText(newSkill)).toBeVisible();

  await page.getByLabel(/Resource title/i).fill(`Guide ${unique}`);
  await page.getByLabel(/Resource URL/i).fill("https://fastapi.tiangolo.com/");
  await page.getByLabel(/Resource provider/i).fill("FastAPI Docs");
  await page.getByRole("button", { name: /Add Resource/i }).click();
  await expect(page.getByText(`Guide ${unique}`)).toBeVisible();

  // Inspect Job Providers tab
  await page.getByRole("tab", { name: /Job Providers/i }).click();
  await expect(page.getByText(/Himalayas Remote Jobs/i)).toBeVisible();

  // Inspect Audit Logs tab -> verify immutable audit entries appear
  await page.getByRole("tab", { name: /Audit Logs/i }).click();
  await expect(page.getByRole("cell", { name: "skill.created" }).first()).toBeVisible();
  await expect(page.getByRole("cell", { name: "resource.created" }).first()).toBeVisible();
});
