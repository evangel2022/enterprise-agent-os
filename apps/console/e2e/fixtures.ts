/* eslint-disable react-hooks/rules-of-hooks */
import { test as base, expect } from "@playwright/test";

import { createAuthStorageState } from "./auth.setup";

export const test = base.extend({
  context: async ({ browser }, use) => {
    const storageState = await createAuthStorageState();
    const sessionEntry = storageState.origins[0]?.sessionStorage[0];
    const context = await browser.newContext({
      baseURL: process.env.PLAYWRIGHT_BASE_URL ?? "http://127.0.0.1:4173",
      viewport: { width: 1440, height: 1000 },
    });
    if (sessionEntry) {
      await context.addInitScript(
        ({ name, value }: { name: string; value: string }) => {
          try {
            window.sessionStorage.setItem(name, value);
          } catch {
            // The page may be on an opaque origin before navigation.
          }
        },
        sessionEntry,
      );
    }
    await use(context);
    await context.close();
  },
});

export { expect };
