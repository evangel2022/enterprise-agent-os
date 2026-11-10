import { expect, test } from "./fixtures";

test.describe("Investor demo lifecycle regression", () => {
  test.setTimeout(90_000);

  test("creates, activates, disables, reactivates, executes and traces one Agent", async ({
    page,
  }) => {
    const suffix = `${String(Date.now())}-${String(Math.floor(Math.random() * 10_000))}`;
    const name = `Investor Lifecycle ${suffix}`;
    const slug = `investor-lifecycle-${suffix}`;
    const description =
      "Demonstrates the governed Agent lifecycle and deterministic runtime for investor review.";

    await page.goto("/agents/new");
    await page.getByLabel("Name").fill(name);
    await page.getByLabel("Slug").fill(slug);
    await page.getByLabel("Description").fill(description);
    await page.getByLabel("Agent type").selectOption("workflow");
    await page.getByLabel("Risk level").selectOption("medium");
    await page.getByRole("button", { name: "Create Agent" }).click();

    await expect(page.getByRole("heading", { name, exact: true })).toBeVisible({
      timeout: 20_000,
    });
    const agentId = new URL(page.url()).pathname.split("/").at(-1);
    expect(agentId).toBeTruthy();
    await expect(page.getByText("Draft", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Revision 1", { exact: true })).toBeVisible();

    await page.getByRole("tab", { name: /Lifecycle Evidence/ }).click();
    await expect(page.getByText("created", { exact: true }).first()).toBeVisible();

    await page.getByRole("button", { name: "Activate", exact: true }).click();
    await expect(page.getByText(/Agent activated successfully/)).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Active", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Revision 2", { exact: true })).toBeVisible();
    await page.getByRole("tab", { name: /Lifecycle Evidence/ }).click();
    await expect(page.getByText("activated", { exact: true }).first()).toBeVisible();

    await page.getByRole("button", { name: "Disable", exact: true }).click();
    await expect(page.getByText(/Agent disabled successfully/)).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Disabled", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Revision 3", { exact: true })).toBeVisible();
    await page.getByRole("tab", { name: /Lifecycle Evidence/ }).click();
    await expect(page.getByText("disabled", { exact: true }).first()).toBeVisible();

    await page.getByRole("button", { name: "Activate", exact: true }).click();
    await expect(page.getByText("Active", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("Revision 4", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Execute", exact: true }).click();
    await page
      .getByLabel("Message")
      .fill("Review supplier risk signals and return a deterministic recommendation.");
    await page.getByRole("button", { name: "Run execution" }).click();
    await expect(page.getByText("Run result", { exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("Succeeded", { exact: true }).first()).toBeVisible();

    const successNotice = page.getByText(/Execution succeeded\. Run /);
    await expect(successNotice).toBeVisible();
    const noticeText = await successNotice.innerText();
    const runId = noticeText.match(/Run ([0-9a-f-]{36})/i)?.[1];
    expect(runId).toBeTruthy();

    await page.getByRole("tab", { name: /Runs/ }).click();
    await expect(page.getByText(runId!, { exact: false }).first()).toBeVisible();

    await page.goto("/runs");
    await expect(page.getByRole("heading", { name: "Runs & Traces", exact: true })).toBeVisible();
    const table = page.getByRole("table", { name: "Tenant execution runs" });
    await expect(table).toBeVisible();
    await page.getByLabel("Filter runs by Agent").selectOption({ label: name });
    await expect(table.getByText(runId!, { exact: false }).first()).toBeVisible();
    await table.getByRole("link", { name: /Open run/ }).first().click();

    await expect(page.getByRole("heading", { name: "Run detail", exact: true })).toBeVisible();
    await expect(page.getByText(runId!, { exact: false }).first()).toBeVisible();
    await expect(page.getByText("Succeeded", { exact: true }).first()).toBeVisible();
    await expect(page.getByText(agentId!, { exact: true }).first()).toBeVisible();
    await expect(page.getByText("deterministic", { exact: true }).first()).toBeVisible();
    await expect(page.getByText("deterministic-echo", { exact: true }).first()).toBeVisible();
    expect(page.url()).toContain(`/runs/${runId!}`);
  });
});
