import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { ScreenTime } from "./ScreenTime";

const policy = (changes: object) =>
  server.use(
    http.get("*/me/screen-time-policy", () =>
      HttpResponse.json({
        local_date: "2027-01-25",
        limit_minutes: 60,
        reason: "Yesterday was 60% done",
        never_limited: ["calls"],
        lifted_at: null,
        set_confirmed_at: null,
        applies: true,
        ...changes,
      }),
    ),
  );

test("the limit, the reason and the way out", async () => {
  policy({});
  let confirmed = false;
  server.use(
    http.post("*/me/screen-time-policy/confirmations", () => {
      confirmed = true;
      return new HttpResponse(null, { status: 204 });
    }),
  );
  show(<ScreenTime />);
  expect(await screen.findByText("Entertainment limit today: 60 minutes")).toBeVisible();
  expect(screen.getByText(/Yesterday was 60% done/)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "I set it" }));
  await expect.poll(() => confirmed).toBe(true);
});

test("once lifted, it says so", async () => {
  policy({ limit_minutes: null, lifted_at: "2027-01-25T18:00:00Z" });
  show(<ScreenTime />);
  expect(await screen.findByText(/Unlimited again/)).toBeVisible();
});

test("in the practice week, it only says what would be", async () => {
  policy({ applies: false });
  show(<ScreenTime />);
  expect(await screen.findByText(/would be 60 minutes/)).toBeVisible();
  expect(screen.queryByRole("button")).toBeNull();
});
