import { defineConfig, devices } from "@playwright/test";
import { fileURLToPath } from "node:url";

const consoleRoot = fileURLToPath(new URL(".", import.meta.url));
const requestedChannel = process.env.PLAYWRIGHT_CHANNEL;
const channelUse =
  requestedChannel === "chrome" || requestedChannel === "msedge"
    ? { channel: requestedChannel }
    : {};
const authToken = process.env.PLAYWRIGHT_AUTH_TOKEN?.trim();
const authUse = authToken ? { extraHTTPHeaders: { Authorization: `Bearer ${authToken}` } } : {};

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [["list"], ["html", { open: "never" }]],
  outputDir: "test-results",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:4173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
    viewport: { width: 1440, height: 1000 },
    ...authUse,
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        ...channelUse,
        viewport: { width: 1440, height: 1000 },
      },
    },
  ],
  webServer: [
    {
      command:
        "uv run --project ../../backend uvicorn app.main:app --app-dir ../../backend --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/api/v1/health",
      cwd: consoleRoot,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      stdout: "pipe",
      stderr: "pipe",
    },
    {
      command: "pnpm exec vite --host 127.0.0.1 --port 4173",
      url: "http://127.0.0.1:4173",
      cwd: consoleRoot,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      stdout: "pipe",
      stderr: "pipe",
    },
  ],
});
