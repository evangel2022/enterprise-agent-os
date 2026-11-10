import { expect, type Page } from "@playwright/test";

export interface E2EAgent {
  name: string;
  slug: string;
}

export function uniqueAgent(): E2EAgent {
  const suffix = `${String(Date.now())}-${String(Math.floor(Math.random() * 10_000))}`;
  return {
    name: `E2E Agent ${suffix}`,
    slug: `e2e-agent-${suffix}`,
  };
}

export async function createDraftAgent(page: Page): Promise<E2EAgent> {
  const agent = uniqueAgent();
  await page.goto("/agents/new");
  await page.getByLabel("Name").fill(agent.name);
  await page.getByLabel("Slug").fill(agent.slug);
  await page.getByRole("button", { name: "Create Agent" }).click();
  await expect(page.getByRole("heading", { name: agent.name, exact: true })).toBeVisible();
  return agent;
}

export async function activateAgent(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Activate" }).click();
  await expect(page.getByText(/Agent activated successfully/)).toBeVisible();
}

export async function executeAgentFromDetail(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Execute", exact: true }).click();
  await page.getByRole("button", { name: "Run execution" }).click();
  await expect(page.getByText("Run result")).toBeVisible({ timeout: 15_000 });
}
