import { expect, test } from "@playwright/test";
import { createQuest, signUp } from "./helpers";

test("a friend joins by link, and is seen only after saying so", async ({
  page,
  browser,
}) => {
  await signUp(page);
  await page.goto("/groups");
  await page.getByLabel("Name").fill("Study Squad");
  await page.getByRole("button", { name: "Create" }).click();
  const link = await page.getByLabel("Invite link").inputValue();

  // Somebody without an account opens the link
  const friend = await (await browser.newContext()).newPage();
  await friend.goto(link);
  await friend.getByRole("link", { name: "Create one" }).click();
  await signUp(friend, { stay: true });
  await friend.getByRole("button", { name: "Join the group" }).click();
  await expect(friend.getByRole("heading", { name: "Study Squad" })).toBeVisible();
  const group = friend.url();

  await friend.goto("/today");
  await createQuest(friend, "Meditate");
  await friend.getByLabel("What did you do?").fill("Ten quiet minutes");
  await friend.getByRole("button", { name: "Mark done" }).click();
  await expect(friend.getByText("Done", { exact: true })).toBeVisible();

  await page.reload();
  await expect(page.getByText("Nobody is on the board yet")).toBeVisible();
  await friend.goto(group);
  await friend.getByLabel("My percentage and my streak").check();
  await friend.getByRole("button", { name: "Save" }).click();
  await expect(friend.getByText("100%")).toBeVisible();
  await page.reload();
  await expect(page.getByText("1 of 1, 1-day streak")).toBeVisible();
});
