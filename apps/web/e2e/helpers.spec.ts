import { expect, test } from "@playwright/test";
import { createQuest, signUp, takePhoto } from "./helpers";

test("the last application completes the task", async ({ page }) => {
  await signUp(page);
  await createQuest(page, "Apply to 2 internships");
  await page.getByRole("link", { name: "Apply to 2 internships" }).click();
  for (const number of [1, 2]) {
    await page.getByLabel("Link to the posting").fill(`https://jobs.example/${number}`);
    await page.getByLabel("Company", { exact: true }).fill(`Company ${number}`);
    await page.getByLabel("Role", { exact: true }).fill("SWE Intern");
    await page.getByRole("button", { name: "I applied" }).click();
    await expect(page.getByText(`${number} / 2 today`)).toBeVisible();
  }
  await expect(page.getByText("Done. Proof: Application log")).toBeVisible();

  await page.getByRole("link", { name: "All your applications" }).click();
  await page.getByLabel("State of Company 1, SWE Intern").selectOption("Interview");
  await expect(page.getByRole("heading", { name: "Interview (1)" })).toBeVisible();
});

test.describe("cooking", () => {
  test.use({ permissions: ["camera"] }); // and no location: a meal has none

  test("from a recipe to the photo of the meal", async ({ page }) => {
    await signUp(page);
    await createQuest(page, "Cook dinner");
    await page.getByRole("link", { name: "Cook dinner" }).click();
    await page.getByRole("button", { name: /^Vegetable omelette/ }).click();
    await page.getByLabel("3 eggs").check();
    await page.getByRole("button", { name: "I cooked it" }).click();
    await page.getByRole("button", { name: "Get my code" }).click();
    await takePhoto(page);
    await expect(page.getByText("Done. Proof: Meal photo")).toBeVisible();
  });
});
