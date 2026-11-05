import { expect, test } from "@playwright/test";

test.describe("Enterprise Agent OS Console", () => {
  test("loads the Overview and live readiness status", async ({ page }) => {
    await page.goto("/");

    await expect(page.getByRole("heading", { name: "Overview", exact: true })).toBeVisible();
    await expect(page.getByText("Read-only Phase 1-A inventory")).toBeVisible();
    await expect(page.getByRole("img", { name: /Agent reference mix/ })).toBeVisible();
    await expect(page.getByText("All systems ready")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("PostgreSQL", { exact: true })).toBeVisible();
  });

  test("filters the agent inventory and opens a record detail", async ({ page }) => {
    await page.goto("/agents");
    const navigation = page.getByRole("navigation", { name: "Primary navigation" });
    await navigation.getByRole("link", { name: "Agents" }).click();

    await expect(page.getByRole("heading", { name: "Agents", exact: true })).toBeVisible();
    await page.getByRole("searchbox", { name: "Search" }).fill("reconciliation");
    await page.getByRole("button", { name: "Apply" }).click();

    await expect(page.getByText("1 of 6 records")).toBeVisible();
    const recordLink = page.getByRole("link", { name: "Invoice Reconciliation", exact: true });
    await expect(recordLink).toBeVisible();
    await recordLink.click();

    await expect(
      page.getByRole("heading", { name: "Invoice Reconciliation", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Read-only Phase 1-A inventory")).toBeVisible();
    await expect(page.getByRole("button", { name: /Run agent/ })).toBeDisabled();

    await page.getByRole("tab", { name: /Declared tools/ }).click();
    await expect(page.getByText("erp.invoice.read")).toBeVisible();
    await expect(page.getByText("Not connected")).toBeVisible();
  });

  test("marks unimplemented modules without fabricated data", async ({ page }) => {
    await page.goto("/policies");

    await expect(page.getByRole("heading", { name: "Policies", exact: true })).toBeVisible();
    await expect(page.getByText("Not implemented", { exact: true })).toBeVisible();
    await expect(page.getByText(/No data is requested, generated, or displayed/)).toBeVisible();
    await expect(page.getByText(/No policies, policy versions, bindings/)).toBeVisible();
  });

  test("navigates on a mobile viewport using the accessible drawer", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");

    await page.getByRole("button", { name: "Open navigation" }).click();
    const dialog = page.getByRole("dialog", { name: "Primary navigation" });
    await expect(dialog).toBeVisible();
    await dialog.getByRole("link", { name: "Settings" }).click();

    await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
    await page.getByRole("switch", { name: "Reduce motion" }).click();
    await expect(page.getByRole("switch", { name: "Reduce motion" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
  });

  test("supports the skip link and keyboard focus", async ({ page }) => {
    await page.goto("/");
    await page.keyboard.press("Tab");
    await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  });
});
