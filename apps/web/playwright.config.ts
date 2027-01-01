import { defineConfig } from "@playwright/test";

// WEB_URL=https://staging.example.com runs the same story against staging.
const url = process.env.WEB_URL ?? "http://localhost:5173";

export default defineConfig({
  testDir: "./e2e",
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: url,
    trace: "on-first-retry", // a full recording, only when something failed
    // Set PW_CHROMIUM to use a browser that is already on the machine.
    launchOptions: { executablePath: process.env.PW_CHROMIUM },
  },
  webServer: {
    command: "npm run dev",
    url,
    reuseExistingServer: !process.env.CI,
  },
});
