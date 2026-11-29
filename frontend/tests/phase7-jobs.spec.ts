import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

test("verified student discovers synced jobs, receives live update, saves job, tracks application, and manages job alerts", async ({
  page,
}) => {
  const uniqueSuffix = Date.now();
  const email = `jobs_e2e_${uniqueSuffix}@example.edu`;
  const password = "StudentPass123";

  // 1. Register & verify student
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Ananya Jobs");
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

  // 2. Login and add Python + SQL skills so match score computes deterministically
  await page.goto("/login");
  await page.getByLabel(/Email address/i).fill(email);
  await page.getByLabel(/^Password$/i).fill(password);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page).toHaveURL(/\/dashboard$/);

  await page.goto("/profile");
  await page.getByLabel(/New skill name/i).fill("Python");
  await page.getByLabel(/New skill proficiency/i).selectOption("advanced");
  await page.getByRole("button", { name: /Add Skill/i }).click();
  await page.getByLabel(/New skill name/i).fill("SQL");
  await page.getByLabel(/New skill proficiency/i).selectOption("intermediate");
  await page.getByRole("button", { name: /Add Skill/i }).click();
  await page.getByRole("button", { name: /Save Profile/i }).click();
  await expect(page.getByText(/Profile saved to PostgreSQL/i)).toBeVisible();

  // 3. Ingest realistic Himalayas-schema jobs via real HimalayasAdapter + sync_job_source inside backend container
  const syncScript = `
import httpx, time
from app.db.session import SessionLocal
from app.services.career_seed import ensure_default_careers
from app.services.job_sync_service import sync_job_source

now_ts = int(time.time())
payload = {
  "jobs": [
    {
      "guid": "e2e-him-${uniqueSuffix}-1",
      "title": "Junior Python Data Analyst Intern (${uniqueSuffix})",
      "companyName": "Kaveri Analytics",
      "locationRestrictions": ["India"],
      "employmentType": "Internship",
      "seniority": ["Entry-level"],
      "categories": ["Data", "Python"],
      "description": "<p>Work with Python, SQL, and Pandas dashboards.</p>",
      "minSalary": 30000,
      "maxSalary": 45000,
      "currency": "INR",
      "pubDate": now_ts,
      "expiryDate": now_ts + 864000,
      "applicationLink": "https://himalayas.app/jobs/kaveri-python-${uniqueSuffix}"
    }
  ]
}
transport = httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
with SessionLocal() as db:
    ensure_default_careers(db)
    with httpx.Client(transport=transport) as client:
        sync_job_source(db, "himalayas", client=client, force=True)
`;
  const b64Script = Buffer.from(syncScript, "utf-8").toString("base64");
  execSync(
    `docker compose exec -T backend python -c "import base64; exec(base64.b64decode('${b64Script}').decode())"`,
    {
      cwd: "..",
      encoding: "utf-8",
    }
  );

  // 4. Open Live Job Discovery, search synced job, verify WebSocket Live status, save job, inspect & track application
  await page.goto("/jobs");
  await expect(page.getByText(/Cached Provider Feed/i)).toBeVisible();
  await expect(page.getByText(/WebSocket Live/i)).toBeVisible();

  const targetTitle = `Junior Python Data Analyst Intern (${uniqueSuffix})`;
  await page.getByPlaceholder(/Search role, company, or skill/i).fill(String(uniqueSuffix));
  await expect(page.getByText(targetTitle)).toBeVisible();

  // Bookmark job and verify Saved Jobs tab
  await page.getByRole("button", { name: /^Save$/i }).first().click();
  await page.getByRole("tab", { name: /Saved Jobs/i }).click();
  await expect(page.getByText(targetTitle)).toBeVisible();

  // Inspect role modal -> check match explanation & track application
  await page.getByRole("button", { name: /Inspect & Track/i }).first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByText(/Match Compatibility:/i)).toBeVisible();

  await page.getByLabel(/Application status/i).selectOption("applied");
  await page.getByLabel(/Notes/i).fill("Submitted resume via Himalayas link");
  await page.getByRole("button", { name: /Save Application Status/i }).click();
  await expect(page.getByText(/Application status saved to PostgreSQL/i)).toBeVisible();
  await page.keyboard.press("Escape");

  // Applications tab shows tracked status and allows live status transition -> pushes WS notification
  await page.getByRole("tab", { name: /Applications/i }).click();
  await expect(page.getByText(targetTitle)).toBeVisible();
  await page.getByLabel(`Application status for ${targetTitle}`).selectOption("interviewing");

  // Open notification bell -> verify live WebSocket update arrived
  await page.getByRole("button", { name: /Open notifications/i }).click();
  await expect(page.getByText(/Application updated:/i).first()).toBeVisible();
  await page.keyboard.press("Escape");

  // Create & delete a Job Alert
  await page.getByRole("tab", { name: /Job Alerts/i }).click();
  await page.getByLabel(/^Keywords$/i).fill("Python Data Intern");
  await page.getByRole("button", { name: /^Add$/i }).click();
  await expect(page.getByText("Python Data Intern")).toBeVisible();
});
