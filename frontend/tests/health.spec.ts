import { expect, test } from "@playwright/test";

test("health page displays backend liveness and Postgres/Redis readiness", async ({ page }) => {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push(msg.text());
    }
  });
  page.on("pageerror", (err) => {
    pageErrors.push(err.message);
  });

  await page.goto("/health");

  await expect(page.getByRole("heading", { name: /PathPilot AI — System Health/i })).toBeVisible();
  await expect(page.getByText("Healthy (HTTP 200)")).toBeVisible();
  await expect(page.getByText("All Ready")).toBeVisible();
  await expect(page.getByText("Connected")).toHaveCount(2);
  await expect(page.getByText(/^req_/)).toBeVisible();

  await page.getByRole("button", { name: /Re-check Services/i }).click();
  await expect(page.getByText("Healthy (HTTP 200)")).toBeVisible();
  await expect(page.getByText("All Ready")).toBeVisible();

  await page.setViewportSize({ width: 375, height: 812 });
  const hasHorizontalOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(hasHorizontalOverflow).toBe(false);

  expect(consoleErrors).toEqual([]);
  expect(pageErrors).toEqual([]);
});
