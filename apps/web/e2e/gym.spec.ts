import { expect, test } from "@playwright/test";
import { createQuest, signUp } from "./helpers";

test("plan a workout, log sets, and see the record", async ({ page }) => {
  await signUp(page);
  await createQuest(page, "Gym");
  await page.getByRole("link", { name: "Gym" }).click();

  await page.getByRole("button", { name: "Arms" }).click();
  const curl = page.getByRole("listitem").filter({ hasText: "Barbell curl" }).first();
  await curl.getByLabel("Barbell curl, weight in kg").fill("32,5");
  await curl.getByLabel("Barbell curl, reps").fill("10");
  await curl.getByRole("button", { name: "Add set" }).click();
  await expect(curl.getByText("1. 32.5 kg × 10")).toBeVisible();
  await expect(page.getByRole("timer")).toContainText("Rest 1:");

  await page.getByRole("button", { name: "Swap Triceps pushdown" }).click();
  await page.getByRole("button", { name: /^Hammer curl/ }).click();
  await expect(page.getByRole("heading", { name: "Hammer curl" })).toBeVisible();

  await page.reload(); // everything is on the server
  await expect(curl.getByText("1. 32.5 kg × 10")).toBeVisible();
  await page.getByRole("link", { name: "Your workouts and records" }).click();
  await page.getByRole("button", { name: /Barbell curl/ }).click();
  await expect(page.getByText(/^\S+.*: 32.5 kg × 10$/)).toBeVisible();
});
