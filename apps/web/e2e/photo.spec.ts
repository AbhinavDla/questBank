import { expect, test } from "@playwright/test";
import { createQuest, signUp } from "./helpers";

const GYM = { latitude: 37.7749, longitude: -122.4194 };
const HOME = { latitude: 37.7929, longitude: -122.4194 }; // 2 km away

test.use({ geolocation: GYM, permissions: ["camera", "geolocation"] });

test("a photo counts at the gym, and not from home", async ({ page, context }) => {
  await signUp(page);
  await createQuest(page, "Gym");
  await page.getByRole("link", { name: "Gym" }).click();

  // Once: what the place looks like
  await page.getByRole("button", { name: "Open the camera" }).click();
  await takePhoto(page);
  const getCode = page.getByRole("button", { name: "Get my code" });
  await getCode.waitFor(); // saved, so now we can walk away

  await context.setGeolocation(HOME);
  await getCode.click();
  await takePhoto(page);
  await expect(page.getByRole("alert")).toContainText("2.0 km away");

  await context.setGeolocation(GYM);
  await page.getByRole("button", { name: "Try again with a new code" }).click();
  await takePhoto(page);
  await expect(page.getByText("Done. Proof: Photo check-in")).toBeVisible();
  await expect(page.getByText("Not accepted")).toBeVisible(); // the first try
});

async function takePhoto(page: import("@playwright/test").Page) {
  const video = page.getByLabel("Live camera");
  await expect
    .poll(() => video.evaluate((v: HTMLVideoElement) => v.videoWidth))
    .toBeGreaterThan(0);
  await page.getByRole("button", { name: "Take photo" }).click();
}
