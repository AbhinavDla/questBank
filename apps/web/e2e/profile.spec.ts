import { expect, test } from "@playwright/test";
import { signUp } from "./helpers";

test("a photo of yourself, and not any file", async ({ page }) => {
  await signUp(page);
  await page.getByRole("link", { name: "Profile" }).click();
  const input = page.getByLabel("New photo of you");
  const text = { name: "me.jpg", mimeType: "image/jpeg", buffer: Buffer.from("no photo") };
  await input.setInputFiles(text);
  await expect(page.getByRole("alert")).toContainText("isn't a photo");

  await input.setInputFiles("public/icon-192.png");
  const photo = page.getByAltText("Your photo");
  await expect(photo).toBeVisible();
  const width = () => photo.evaluate((img: HTMLImageElement) => img.naturalWidth);
  await expect.poll(width).toBe(192); // it really loaded
  await page.getByRole("button", { name: "Remove" }).click();
  await expect(photo).toBeHidden();
});
