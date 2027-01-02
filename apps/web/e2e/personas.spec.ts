import { readFile } from "node:fs/promises";
import { expect, test as base, type APIRequestContext } from "@playwright/test";
import { day } from "./helpers";

// The scenarios of docs/personas.md. "Given" goes through the API, because it's fast and
// can't fail for a reason that isn't the test's. "When" and "Then" use the screen.
const API = process.env.API_URL ?? "http://localhost:8000";
const EVERY_DAY = [1, 2, 3, 4, 5, 6, 7];

class Given {
  constructor(private readonly request: APIRequestContext) {}

  async post(path: string, data: object = {}) {
    const response = await this.request.post(`${API}${path}`, {
      data,
      headers: { "Idempotency-Key": crypto.randomUUID() },
    });
    expect(response.ok(), `${path}: ${await response.text()}`).toBeTruthy();
    return response;
  }

  quest(title: string, more: object = {}) {
    return this.post("/quests", { title, days_of_week: EVERY_DAY, ...more });
  }
}

/** A fresh, logged-in person for each test. The page shares the request's cookies. */
const test = base.extend<{ given: Given }>({
  given: async ({ page }, run) => {
    const given = new Given(page.request);
    await given.post("/auth/signup", {
      email: `e2e-${crypto.randomUUID()}@example.com`,
      password: "correct horse battery",
      display_name: "E2E",
      timezone: "UTC",
    });
    await run(given);
  },
});
test.use({ timezoneId: "UTC" });

test("David locks $70 on two quests and sees today's shares", async ({ page, given }) => {
  await given.post("/me/practice-week/end");
  await given.quest("Read 20 pages", { verification_method: "honor" });
  await given.quest("Meditate", { verification_method: "honor" });
  await given.post("/wallet/deposits", { amount_cents: 7000 });
  await given.post("/pledges", {
    money_cents: 7000,
    starts_on: day(0),
    ends_on: day(6),
    honor_ok: true,
  });

  await page.goto("/today");
  await expect(page.getByText("$5.00")).toHaveCount(2);
  const reading = page.getByRole("listitem").filter({ hasText: "Read 20 pages" });
  await reading.getByLabel("What did you do?").fill("Chapter four");
  await reading.getByRole("button", { name: "Mark done" }).click();
  await expect(reading.getByText("Done", { exact: true })).toBeVisible();

  await page.goto("/money");
  await expect(page.getByLabel("Earned back")).toHaveText("$5.00");
  await expect(page.getByLabel("Locked", { exact: true })).toHaveText("$65.00");
});

test("Sam stakes screen time only, and never sees an amount", async ({ page, given }) => {
  await page.request.patch(`${API}/me`, { data: { money_stake_enabled: false } });
  await given.post("/me/practice-week/end");
  await given.quest("Study for an hour", { verification_method: "honor" });
  await given.post("/pledges", {
    screen_time_enabled: true,
    starts_on: day(0),
    ends_on: day(6),
    honor_ok: true,
  });

  await page.goto("/today");
  await expect(page.getByText("Study for an hour")).toBeVisible();
  await expect(page.locator("main")).not.toContainText("$");
  await expect(page.getByRole("link", { name: "Money" })).toBeHidden();
  await page.goto("/progress");
  await expect(page.getByRole("heading", { name: "This week" })).toBeVisible();
  await expect(page.locator("main")).not.toContainText("$");
});

test("Alex starts with a practice week, and can't lock a pledge yet", async ({
  page,
  given,
}) => {
  await given.quest("Cook dinner");
  await page.goto("/today");
  await expect(page.getByText(/Practice week/)).toBeVisible();
  const refused = await page.request.post(`${API}/pledges`, {
    data: { screen_time_enabled: true, starts_on: day(0), ends_on: day(6) },
    headers: { "Idempotency-Key": crypto.randomUUID() },
  });
  expect(refused.status()).toBe(409);
});

test("Omar exports his data, deletes his account, and is logged out", async ({
  page,
  given,
}) => {
  await given.quest("Physiotherapy", { verification_method: "honor" });
  await page.goto("/profile");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download everything" }).click();
  const file = await (await download).path();
  expect(await readFile(file, "utf8")).toContain("Physiotherapy");

  await page.getByText("Delete my account").click();
  await page.getByLabel("Your password").fill("correct horse battery");
  await page.getByRole("button", { name: "Delete it for good" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/today");
  await expect(page).toHaveURL(/\/login/); // the session is gone as well
});
