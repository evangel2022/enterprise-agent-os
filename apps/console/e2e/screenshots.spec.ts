import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import { expect, test } from "./fixtures";

const screenshotsDirectory = fileURLToPath(
  new URL("./test-results/e2e-screenshots", import.meta.url),
);

test("capture the current Console surfaces", async ({ page }) => {
  await mkdir(screenshotsDirectory, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Agent Operations", exact: true })).toBeVisible();
  await expect(page.getByText("Total Agents", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText("Platform Healthy", { exact: true })).toBeVisible();
  await expect(page.getByText("Execution trend", { exact: true })).toBeVisible();
  await page.screenshot({
    path: `${screenshotsDirectory}/overview.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Agent Operations", exact: true })).toBeVisible();
  await expect(page.getByText("Total Agents", { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByText("Execution trend", { exact: true })).toBeVisible();
  await expect(page.getByText("Platform Healthy", { exact: true })).toBeVisible();
  await page.screenshot({
    path: `${screenshotsDirectory}/overview-laptop.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.goto("/agents");
  await expect(page.getByRole("heading", { name: "Agents", exact: true })).toBeVisible();
  await page.screenshot({
    path: `${screenshotsDirectory}/agents.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.goto("/runs");
  await expect(page.getByRole("heading", { name: "Runs & Traces", exact: true })).toBeVisible();
  await page.screenshot({
    path: `${screenshotsDirectory}/runs.png`,
    fullPage: true,
    animations: "disabled",
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Agent Operations", exact: true })).toBeVisible();
  await expect(page.getByText("Total Agents", { exact: true })).toBeVisible();
  await expect(page.getByText("Platform Healthy", { exact: true })).toBeVisible();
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
