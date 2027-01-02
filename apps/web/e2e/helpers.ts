import { expect, type Page } from "@playwright/test";

/** A date in the browser's own time zone, as YYYY-MM-DD. */
export function day(offset: number): string {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return date.toLocaleDateString("en-CA");
}

/** A new account each time, so no test depends on an earlier one. */
export async function signUp(page: Page, { stay = false } = {}) {
  if (!stay) await page.goto("/register");
  await page.getByLabel("Name").fill("Demo");
  await page.getByLabel("Email").fill(`demo-${crypto.randomUUID()}@example.com`);
  await page.getByLabel("Password").fill("correct horse battery");
  await page.getByRole("button", { name: "Sign up" }).click();
  if (stay) return page.waitForURL("**/join/*");
  await page.getByRole("link", { name: /Skip/ }).click();
  await page.waitForURL("**/today");
}

/** Due every day. The type and the proof are guessed from the title. */
export async function createQuest(page: Page, title: string) {
  await page.getByRole("link", { name: "Create a quest" }).click();
  await page.getByLabel("Title", { exact: true }).fill(title);
  for (const name of ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) {
    await page.getByLabel(name).check();
  }
  await page.getByRole("button", { name: "Save" }).click();
  await page.getByRole("heading", { name: "Today" }).waitFor();
}

/** With Chromium's made-up camera. */
export async function takePhoto(page: Page) {
  const video = page.getByLabel("Live camera");
  await expect
    .poll(() => video.evaluate((v: HTMLVideoElement) => v.videoWidth))
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Take photo" }).click();
}
