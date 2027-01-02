import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { Sorting } from "../today/Sorting";
import type { Occurrence } from "../api/client";
import { addDays, startOfWeek, WeekPage } from "./WeekPage";

test("weeks start on the day you chose", () => {
  expect(startOfWeek("2027-01-06", 1)).toBe("2027-01-04"); // Wednesday, from Monday
  expect(startOfWeek("2027-01-06", 7)).toBe("2027-01-03"); // from Sunday
  expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
});

test("seven days, also the empty ones, and the next week", async () => {
  const asked: (string | null)[] = [];
  server.use(
    http.get("*/me", () => HttpResponse.json({ week_start: 7 })),
    http.get("*/today", () => HttpResponse.json({ local_date: "2027-01-06" })),
    http.get("*/calendar", ({ request }) => {
      asked.push(new URL(request.url).searchParams.get("week_of"));
      return HttpResponse.json([
        { quest_id: "q", title: "Meditate", day: "2027-01-05", status: "missed" },
      ]);
    }),
  );
  show(<WeekPage />);
  expect(await screen.findByText("Missed")).toBeVisible();
  expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(7);
  await userEvent.click(screen.getByRole("button", { name: "Later" }));
  await expect.poll(() => asked).toEqual(["2027-01-06", "2027-01-13"]);
  expect(screen.getByRole("button", { name: "Later" })).toBeDisabled();
});

test("moving a card down and saving sends the whole order", async () => {
  let sent: unknown;
  server.use(
    http.put("*/quests/order", async ({ request }) => {
      sent = await request.json();
      return new HttpResponse(null, { status: 204 });
    }),
  );
  const cards = [
    { quest_id: "a", title: "Gym" },
    { quest_id: "a", title: "Gym" }, // yesterday's, on a card of its own
    { quest_id: "b", title: "Read" },
  ] as Occurrence[];
  show(<Sorting occurrences={cards} onDone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Move Gym down" }));
  await userEvent.click(screen.getByRole("button", { name: "Save this order" }));
  await expect.poll(() => sent).toEqual({ quest_ids: ["b", "a"] });
});
