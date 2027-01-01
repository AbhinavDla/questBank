import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: "http://localhost:5173",
    trace: "on-first-retry", // a full recording, only when something failed
    // Set PW_CHROMIUM to use a browser that is already on the machine.
    launchOptions: { executablePath: process.env.PW_CHROMIUM },
  },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: !process.env.CI,
  },
});
