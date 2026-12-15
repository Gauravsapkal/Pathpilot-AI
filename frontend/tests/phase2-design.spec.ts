import { expect, test } from "@playwright/test";

const PUBLIC_DESIGN_ROUTES = [
  { path: "/", heading: /Your Skills\. Your Potential\./i },
  { path: "/login", heading: /Welcome back/i },
  { path: "/register", heading: /Create your student account/i },
  { path: "/verify-email", heading: /Verify your email/i },
  { path: "/reset-password", heading: /Set a new password/i },
  { path: "/careers", heading: /Career Exploration/i },
  { path: "/jobs", heading: /Job Discovery/i },
];

test.describe("Phase 2 Design System & Protected Route Guards", () => {
  test("public routes render cleanly without console errors or mobile overflow", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));

    for (const route of PUBLIC_DESIGN_ROUTES) {
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.goto(route.path);
      await expect(page.getByRole("heading", { name: route.heading }).first()).toBeVisible();

      await page.setViewportSize({ width: 375, height: 812 });
      const mobileOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(mobileOverflow, `Horizontal overflow on mobile for ${route.path}`).toBe(false);
    }

    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });

  test("unauthenticated visitors to protected routes redirect to login", async ({ page }) => {
    for (const protectedPath of ["/dashboard", "/profile", "/admin", "/settings"]) {
      await page.goto(protectedPath);
      await expect(page).toHaveURL(/\/login$/);
    }
  });

  test("interactive navigation, tabs, forms, and keyboard-accessible modals work", async ({
    page,
  }) => {
    await page.goto("/careers");
    await expect(page.getByRole("tab", { name: /All Tracks 12/i })).toBeVisible();
    await page.getByRole("tab", { name: /Data & AI/i }).click();
    await expect(page.getByText("Data Analyst")).toBeVisible();

    await page.getByRole("button", { name: /Inspect Track/i }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();

    await page.goto("/jobs");
    await page.getByPlaceholder(/Search role, location, or skill/i).fill("Frontend");
    await expect(page.getByText(/Frontend Engineering Intern/i)).toBeVisible();

    await page.goto("/register");
    await page.getByRole("button", { name: /Create Student Account/i }).click();
    await expect(page.getByText(/Full name must be at least 2 characters/i)).toBeVisible();
  });

  test("desktop workspace sidebar stays sticky on scroll and toggles visibility cleanly", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/careers");

    const sidebar = page.getByRole("complementary", { name: /Primary sidebar/i });
    await expect(sidebar).toBeVisible();

    const initialBox = await sidebar.boundingBox();
    expect(initialBox).not.toBeNull();
    expect(initialBox!.width).toBeGreaterThan(240);
    expect(Math.round(initialBox!.y)).toBe(0);

    await page.evaluate(() => window.scrollTo(0, 500));
    await page.waitForTimeout(100);
    const scrolledBox = await sidebar.boundingBox();
    expect(scrolledBox).not.toBeNull();
    expect(Math.round(scrolledBox!.y)).toBe(0);

    await page.getByRole("button", { name: /Hide navigation sidebar/i }).click();
    await expect
      .poll(async () => (await sidebar.boundingBox())?.width ?? 0)
      .toBeLessThan(5);

    await page.reload();
    await expect
      .poll(async () => (await sidebar.boundingBox())?.width ?? 0)
      .toBeLessThan(5);

    await page.getByRole("button", { name: /Show navigation sidebar/i }).click();
    await expect
      .poll(async () => (await sidebar.boundingBox())?.width ?? 0)
      .toBeGreaterThan(240);
  });
});
