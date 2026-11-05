import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import { expect, test } from "@playwright/test";

const screenshotsDirectory = fileURLToPath(new URL("../../../docs/screenshots", import.meta.url));

test("capture the implemented Phase 1-A surfaces", async ({ page }) => {
  await mkdir(screenshotsDirectory, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 1000 });

  await page.goto("/");
  await expect(page.getByText("All systems ready")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("img", { name: /Agent reference mix/ })).toBeVisible();
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({
    path: `${screenshotsDirectory}/overview.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.goto("/agents");
  await expect(
    page.getByRole("link", { name: "Customer Support Triage", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: `${screenshotsDirectory}/agents.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.goto("/agents/invoice-reconciliation");
  await expect(
    page.getByRole("heading", { name: "Invoice Reconciliation", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: `${screenshotsDirectory}/agent-detail.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
  await page.waitForTimeout(800);
  const horizontalOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(horizontalOverflow).toBe(false);
  await page.screenshot({
    path: `${screenshotsDirectory}/overview-mobile.png`,
    fullPage: true,
    animations: "disabled",
  });
});
