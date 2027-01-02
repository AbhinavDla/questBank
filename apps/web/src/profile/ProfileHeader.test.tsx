import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { initials, ProfileHeader } from "./ProfileHeader";

const user = {
  display_name: "Maya Rao",
  avatar_url: null,
  money_stake_enabled: false,
  created_at: "2026-11-03T10:00:00Z",
} as Parameters<typeof ProfileHeader>[0]["user"];

test("one or two initials", () => {
  expect(["Sam", "Ana María Ruiz", " élise  b "].map(initials)).toEqual(["S", "AR", "ÉB"]);
});

// The photo itself needs a real browser: e2e/profile.spec.ts
test("numbers that fit the person's stakes", async () => {
  server.use(
    http.get("*/me/stats", () =>
      HttpResponse.json({
        month: { percent: 80, current_streak: 3, best_streak: 9 },
        earned_back: 7000,
        forfeited: 500,
      }),
    ),
    http.get("*/me/overview", () =>
      HttpResponse.json({ freezes_left: 1, appeals_left: 3, unlimited_days: null, unlocks: [] }),
    ),
  );
  show(<ProfileHeader user={user} />);
  expect(await screen.findByText("80%")).toBeVisible();
  expect(screen.getByText("Member since November 2026")).toBeVisible();
  expect(await screen.findByText("Freeze days left")).toBeVisible();
  expect(screen.queryByText("$70.00")).toBeNull(); // no money at stake, no amounts
  expect(screen.queryByText(/Unlimited days/)).toBeNull();
});
