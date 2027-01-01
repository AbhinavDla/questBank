import type { Page } from "@playwright/test";

/** A date in the browser's own time zone, as YYYY-MM-DD. */
export function day(offset: number): string {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return date.toLocaleDateString("en-CA");
}

/** A new account each time, so no test depends on an earlier one. */
export async function signUp(page: Page) {
  await page.goto("/register");
  await page.getByLabel("Name").fill("Demo");
  await page.getByLabel("Email").fill(`demo-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("correct horse battery");
  await page.getByRole("button", { name: "Sign up" }).click();
  await page.waitForURL("**/today");
}
