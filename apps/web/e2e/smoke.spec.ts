import { expect, test } from "@playwright/test";

// After a deploy: WEB_URL=https://... SMOKE_EMAIL=... SMOKE_PASSWORD=... npx playwright test smoke
// It only reads, so it leaves nothing behind in production.
const { SMOKE_EMAIL: email, SMOKE_PASSWORD: password } = process.env;

test("smoke: the main screens load for a test account", async ({ page }) => {
  test.skip(!email || !password, "Set SMOKE_EMAIL and SMOKE_PASSWORD to run this");
  const failures: string[] = [];
  page.on("response", (r) => {
    if (r.status() >= 500) failures.push(`${r.status()} ${r.url()}`);
  });

  await page.goto("/login");
  await page.getByLabel("Email").fill(email!);
  await page.getByLabel("Password").fill(password!);
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Today" })).toBeVisible();
  for (const path of ["/quests", "/progress", "/profile"]) {
    await page.goto(path);
    await expect(page.getByRole("heading").first()).toBeVisible();
  }
  expect(failures).toEqual([]);
});
