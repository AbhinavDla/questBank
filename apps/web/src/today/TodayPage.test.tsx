import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { TodayPage } from "./TodayPage";

const answer = (body: object, status = 200) =>
  server.use(http.get("*/today", () => HttpResponse.json(body, { status })));

const day = (...occurrences: object[]) => ({
  local_date: "2027-01-04",
  progress: { done: 1, total: 3, percent: 33 },
  occurrences,
});

test("a new user sees one clear next step", async () => {
  answer(day());
  show(<TodayPage />);
  expect(screen.getByRole("status")).toBeInTheDocument();
  expect(await screen.findByRole("link", { name: "Create a quest" })).toBeVisible();
});

test("the ring and the cards show where the day stands", async () => {
  answer(day({ id: "1", title: "Gym", task_type: "gym", status: "completed" }));
  show(<TodayPage />);
  expect(await screen.findByRole("img", { name: "33% done" })).toBeVisible();
  expect(screen.getByText("Done")).toBeVisible();
});

test("money, time and strength of what is done", async () => {
  const task = { task_type: "general", share_cents: 1000, verification_method: "timer" };
  answer(
    day(
      {
        ...task,
        id: "1",
        title: "Guitar",
        status: "completed",
        completed_via: "timer",
        completed_at: "2027-01-04T18:30:00Z",
      },
      { ...task, id: "2", title: "Read", status: "pending" },
      { ...task, id: "3", title: "Gym", status: "frozen" },
    ),
  );
  show(<TodayPage />);
  expect(await screen.findByText("$10.00 earned today of $20.00 at stake")).toBeVisible();
  expect(screen.getByText(/, Medium$/)).toBeVisible();
});

test("a finished pledge sums itself up", async () => {
  answer(day());
  const pledge = {
    id: "p",
    status: "completed",
    money_cents: 7000,
    earned_total: 6000,
    forfeited_total: 1000,
  };
  const result = { percent: 86, best_streak: 4, makeups_done: 1, quest_ids: ["q"] };
  server.use(
    http.get("*/pledges", () => HttpResponse.json([pledge])),
    http.get("*/pledges/p/result", () => HttpResponse.json(result)),
  );
  show(<TodayPage />);
  expect(await screen.findByText("86%")).toBeVisible();
  expect(screen.getByText("$10.00 will roll into your next pledge.")).toBeVisible();
  expect(screen.getByRole("link", { name: /same quests/ })).toHaveAttribute("href", "/money");
});

test("a makeup says what it takes, and until when", async () => {
  const makeup = { missed_on: "2027-01-03", status: "pending", own_card: true };
  const method = { verification_method: "timer", status: "pending" };
  answer(
    day(
      { id: "1", title: "Guitar", ...method, makeup },
      { id: "2", title: "Read", ...method, target_count: 30, makeup: { ...makeup, own_card: false } },
    ),
  );
  show(<TodayPage />);
  expect(await screen.findByText(/Makeup from Sunday. Today is the last day/)).toBeVisible();
  expect(screen.getByText("30 more today makes up for Sunday.")).toBeVisible();
});

test("an error offers a retry", async () => {
  answer({ error: { code: "internal_error", message: "Something broke" } }, 500);
  show(<TodayPage />);
  expect(await screen.findByRole("button", { name: "Retry" })).toBeVisible();
});
