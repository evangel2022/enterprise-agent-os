import type { Page } from "@playwright/test";

import { expect, test } from "./fixtures";
import { activateAgent, createDraftAgent } from "./helpers";

const meta = {
  request_id: "e2e-request",
  timestamp: "2026-11-08T12:00:00Z",
};

const unknownRun = {
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  tenant_id: "11111111-1111-4111-8111-111111111111",
  agent_id: "22222222-2222-4222-8222-222222222222",
  agent_revision: 1,
  actor_user_id: "33333333-3333-4333-8333-333333333333",
  request_id: "historical-unknown",
  trace_id: "44444444-4444-4444-8444-444444444444",
  status: "failed",
  input: { message: "Prior execution" },
  output: null,
  error: {
    code: "execution_interrupted_outcome_unknown",
    message: "Provider outcome is unknown.",
  },
  created_at: "2026-11-08T11:00:00Z",
  started_at: "2026-11-08T11:00:00.1Z",
  completed_at: "2026-11-08T11:00:00.2Z",
};

const createdRun = {
  ...unknownRun,
  id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
  status: "succeeded",
  error: null,
  output: { runtime: "deterministic-echo" },
};

async function mockFailedHistory(page: Page) {
  await page.route("**/api/v1/runs?**", async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname !== "/api/v1/runs" || url.searchParams.get("status") !== "failed") {
      await route.continue();
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        data: {
          items: [unknownRun],
          next_cursor: null,
          has_more: false,
        },
        meta,
      }),
    });
  });
}

test.describe("Unknown execution outcome safety", () => {
  test("warns, cancels, and confirms with a new idempotency key", async ({ page }) => {
    const agent = await createDraftAgent(page);
    await activateAgent(page);
    await mockFailedHistory(page);
    await page.reload();
    const executeRequests: string[] = [];
    await page.route("**/api/v1/agents/*/execute", async (route) => {
      const headers = route.request().headers();
      executeRequests.push(headers["idempotency-key"] ?? "");
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ data: createdRun, meta }),
      });
    });

    await page.getByRole("button", { name: "Execute", exact: true }).click();
    await page.getByRole("button", { name: "Run execution" }).click();
    const dialog = page.getByRole("dialog", {
      name: "Previous execution outcome is unknown",
    });
    await expect(dialog).toBeVisible();
    expect(executeRequests).toHaveLength(0);
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toBeHidden();
    expect(executeRequests).toHaveLength(0);

    await page.getByRole("button", { name: "Execute", exact: true }).click();
    await page.getByRole("button", { name: "Run execution" }).click();
    await dialog.getByRole("button", { name: "Execute anyway" }).click();
    await expect(page.getByText("Execution succeeded", { exact: false })).toBeVisible();
    expect(executeRequests).toHaveLength(1);
    expect(executeRequests[0]).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
    );
    void agent;
  });

  test("blocks execution when the full history check fails", async ({ page }) => {
    const agent = await createDraftAgent(page);
    await activateAgent(page);
    await page.route("**/api/v1/runs?**", async (route) => {
      const url = new URL(route.request().url());
      if (url.pathname === "/api/v1/runs" && url.searchParams.get("status") === "failed") {
        await route.fulfill({
          status: 500,
          contentType: "application/json",
          body: JSON.stringify({
            error: { code: "internal_error", message: "History unavailable.", details: null },
            meta,
          }),
        });
        return;
      }
      await route.continue();
    });
    await page.reload();
    const executeRequests: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("/execute")) {
        executeRequests.push(request.url());
      }
    });

    await page.getByRole("button", { name: "Execute", exact: true }).click();
    await page.getByRole("button", { name: "Run execution" }).click();
    await expect(page.getByText(/本次执行已阻止/).first()).toBeVisible();
    expect(executeRequests).toHaveLength(0);
    void agent;
  });
});
