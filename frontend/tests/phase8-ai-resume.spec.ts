import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";

function createValidPdfBuffer(lines: string[]): Buffer {
  const escapedLines = lines
    .map((line, idx) => `BT /F1 12 Tf 50 ${740 - idx * 20} Td (${line.replace(/[()\\]/g, "")}) Tj ET`)
    .join("\n");
  const stream = `${escapedLines}\n`;

  const objects: string[] = [
    "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
    "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
    "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
    `4 0 obj\n<< /Length ${Buffer.byteLength(stream, "utf-8")} >>\nstream\n${stream}endstream\nendobj\n`,
    "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
  ];

  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [0];
  for (const obj of objects) {
    offsets.push(Buffer.byteLength(pdf, "utf-8"));
    pdf += obj;
  }
  const xrefOffset = Buffer.byteLength(pdf, "utf-8");
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objects.length; i += 1) {
    pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`;
  return Buffer.from(pdf, "utf-8");
}

test("student uses AI Career Assistant in rules fallback, toggles consent, analyzes PDF resume ephemerally, and deletes analysis", async ({
  page,
}) => {
  const email = `ai_resume_${Date.now()}@example.edu`;
  const password = "StudentPass123";

  // 1. Register & verify
  await page.goto("/register");
  await page.getByLabel(/Full name/i).fill("Kavya AI");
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

  // 2. AI Assistant with consent disabled -> clearly labeled Rules-Based Demo Fallback
  await page.goto("/assistant");
  await expect(page.getByText(/Privacy Mode Active/i)).toBeVisible();
  await page.getByRole("button", { name: /New Chat Thread/i }).click();
  await expect(page.getByText(/No PII Shared/i)).toBeVisible();

  await page.getByLabel(/Ask the AI Career Assistant/i).fill("How should I close my skill gaps?");
  await page.getByRole("button", { name: /^Send$/i }).click();
  await expect(page.getByText(/Rules-Based Demo Mode/i)).toBeVisible();
  await expect(page.getByText(/Rules-Based Demo Fallback/i)).toBeVisible();

  // Enable AI consent in Settings and confirm Assistant reflects consent enabled
  await page.goto("/settings");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Save Privacy Settings/i }).click();
  await expect(page.getByText(/Privacy preference saved/i)).toBeVisible();

  await page.goto("/assistant");
  await expect(page.getByText(/AI Data Consent Enabled/i)).toBeVisible();

  // 3. Resume Analyser -> upload valid PDF ephemerally -> verify extraction -> delete
  await page.goto("/resume");
  await expect(page.getByText(/Ephemeral PDF Processing by Default/i)).toBeVisible();

  const pdfBuffer = createValidPdfBuffer([
    "EDUCATION",
    "BTech Computer Science 2026 CGPA 8.9",
    "SKILLS",
    "Python SQL Pandas Git",
    "PROJECTS",
    "Built FastAPI sales dashboard with Pandas",
  ]);
  await page.getByLabel(/Resume File/i).setInputFiles({
    name: "kavya_resume.pdf",
    mimeType: "application/pdf",
    buffer: pdfBuffer,
  });
  await page.getByRole("button", { name: /Analyze Resume PDF/i }).click();

  await expect(page.getByText(/Ephemeral \(Discarded\)/i)).toBeVisible();
  await expect(page.getByRole("heading", { name: /Extracted Skills/i })).toBeVisible();
  await expect(page.getByText("Python", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Pandas", { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("heading", { name: /Missing Target Keywords/i })).toBeVisible();

  // Delete saved analysis summary -> empty state returns
  await page.getByRole("button", { name: /Delete analysis kavya_resume\.pdf/i }).click();
  await expect(page.getByText(/No resume analyses yet/i)).toBeVisible();
});
