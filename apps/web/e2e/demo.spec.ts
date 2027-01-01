import { expect, test } from "@playwright/test";
import { day, signUp } from "./helpers";

test("a pledged task pays its share back", async ({ page }) => {
  await signUp(page);

  await page.getByRole("link", { name: "Create a quest" }).click();
  await page.getByLabel("Title", { exact: true }).fill("Meditate");
  for (const name of ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) {
    await page.getByLabel(name).check();
  }
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("heading", { name: "Today" })).toBeVisible();

  await page.getByRole("link", { name: "Money" }).click();
  await page.getByLabel("Money to set aside").fill("100");
  await page.getByRole("button", { name: "Add to my wallet" }).click();
  await expect(page.getByLabel("Wallet", { exact: true })).toHaveText("$100.00");
  await page.getByLabel("Amount in dollars").fill("60");
  await page.getByLabel("First day").fill(day(0));
  await page.getByLabel("Last day").fill(day(6));
  await expect(page.getByText("7 tasks, $60.00 in total")).toBeVisible();
  await page.getByRole("button", { name: "Lock it" }).click();
  await expect(page.getByLabel("Locked", { exact: true })).toHaveText("$60.00");

  await page.getByRole("link", { name: "Today" }).click();
  await page.getByLabel("What did you do?").fill("Ten quiet minutes");
  await page.getByRole("button", { name: "Mark done" }).click();
  await expect(page.getByText("Done", { exact: true })).toBeVisible();

  await page.getByRole("link", { name: "Money" }).click();
  await expect(page.getByLabel("Earned back")).toHaveText("$8.57");
  await expect(page.getByLabel("Locked", { exact: true })).toHaveText("$51.43");
});
