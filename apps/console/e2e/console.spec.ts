import { expect, test } from "./fixtures";
import { createDraftAgent, uniqueAgent } from "./helpers";

test.describe("Enterprise Agent OS Console", () => {
  test("loads the authenticated Agent Operations dashboard from the live summary API", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(page.getByRole("heading", { name: "Agent Operations", exact: true })).toBeVisible();
    await expect(page.getByText("Total Agents", { exact: true })).toBeVisible({
      timeout: 20_000,
    });
    await expect(page.getByText("Platform Healthy", { exact: true })).toBeVisible();
    await expect(page.getByText("Success Rate", { exact: true })).toBeVisible();
    await expect(page.getByText("Execution trend", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Show last 7 days of Run metrics" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect(page.getByRole("button", { name: "Refresh" })).toBeVisible();
    await expect(page.getByText("Recent Runs", { exact: true })).toBeVisible();
    await expect(page.getByRole("link", { name: /Agent Registry/ })).toBeVisible();
  });

  test("switches the Operations Run window to 30 days", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Total Agents", { exact: true })).toBeVisible({
      timeout: 20_000,
    });

    await page.getByRole("button", { name: "Show last 30 days of Run metrics" }).click();

    await expect(
      page.getByRole("button", { name: "Show last 30 days of Run metrics" }),
    ).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByText(/Run metrics: Last 30 days/)).toBeVisible();
    await expect(page.getByText("Execution trend", { exact: true })).toBeVisible();
  });

  test("opens Global Runs from Operational attention", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Total Agents", { exact: true })).toBeVisible({
      timeout: 20_000,
    });

    await page.getByRole("link", { name: /Unknown Outcome/ }).first().click();

    await expect(page.getByRole("heading", { name: "Runs & Traces", exact: true })).toBeVisible();
    await expect(page).toHaveURL(/\/runs$/);
  });

  test("creates a draft Agent through the registry form", async ({ page }) => {
    const agent = uniqueAgent();
    await page.goto("/agents/new");

    await expect(page.getByRole("heading", { name: "New Agent", exact: true })).toBeVisible();
    await page.getByLabel("Name").fill(agent.name);
    await page.getByLabel("Slug").fill(agent.slug);
    await page.getByRole("button", { name: "Create Agent" }).click();

    await expect(page.getByRole("heading", { name: agent.name, exact: true })).toBeVisible();
    await expect(page.getByText("Draft", { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("button", { name: "Activate" })).toBeVisible();
  });

  test("shows the planned Policies page without fabricated policy data", async ({ page }) => {
    await page.goto("/policies");

    await expect(page.getByRole("heading", { name: "Policies", exact: true })).toBeVisible();
    await expect(page.getByText("Not implemented", { exact: true })).toBeVisible();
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
    const skipLink = page.getByRole("link", { name: "Skip to content" });
    await expect(skipLink).toBeVisible();
    await skipLink.focus();
    await expect(skipLink).toBeFocused();
  });

  test("shows the global Runs workbench and a direct Run detail", async ({ page }) => {
    const agent = await createDraftAgent(page);
    await page.getByRole("button", { name: "Activate" }).click();
    await expect(page.getByText(/Agent activated successfully/)).toBeVisible();
    await page.getByRole("button", { name: "Execute", exact: true }).click();
    await page.getByRole("button", { name: "Run execution" }).click();
    await expect(page.getByText("Run result")).toBeVisible({ timeout: 15_000 });

    await page.goto("/runs");
    await expect(page.getByRole("heading", { name: "Runs & Traces", exact: true })).toBeVisible();
    const table = page.getByRole("table", { name: "Tenant execution runs" });
    await expect(table).toBeVisible();
    await page.getByLabel("Filter runs by Agent").selectOption({ label: agent.name });
    await expect(table.getByText(agent.name)).toBeVisible();
    await table.getByRole("link", { name: /Open run/ }).first().click();

    await expect(page.getByRole("heading", { name: "Run detail", exact: true })).toBeVisible();
    await expect(page.getByText("Run result")).toBeVisible();
    const detailUrl = page.url();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Run detail", exact: true })).toBeVisible();
    expect(page.url()).toBe(detailUrl);
  });
});
