import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { GroupPage } from "./GroupPage";

const off = { share_completion: false, share_titles: false, share_lifts: false };
const group = {
  id: "g",
  name: "Study Squad",
  invite_code: "abc",
  is_mine: false,
  me: off,
  members: [
    { user_id: "a", display_name: "Alice", is_owner: true },
    { user_id: "b", display_name: "Bob", is_owner: false },
  ],
};
const place = { user_id: "a", display_name: "Alice", done: 3, due: 4, percent: 75, streak: 2, place: 1 };

const open = (change: object = {}) => {
  server.use(http.get("*/groups/g", () => HttpResponse.json({ ...group, ...change })));
  show(<GroupPage />, "/groups/g", "/groups/:id");
};

beforeEach(() =>
  server.use(
    http.get("*/me", () => HttpResponse.json({ id: "b" })),
    http.get("*/groups/g/leaderboard", () => HttpResponse.json([place])),
    http.get("*/groups/g/feed", () => HttpResponse.json([])),
    http.get("*/groups/g/lifts", () =>
      HttpResponse.json({ unit: "kg", lifts: [], private: ["Alice"] }),
    ),
  ),
);

test("the board says how much, not only who won", async () => {
  open();
  expect(await screen.findByText("75%")).toBeVisible();
  expect(screen.getByText("3 of 4, 2-day streak")).toBeVisible();
});

test("sharing starts off, and one switch is one switch", async () => {
  let sent: unknown;
  server.use(
    http.put("*/groups/g/me", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json(group);
    }),
  );
  open();
  const lifts = await screen.findByLabelText("My best lifts");
  expect(screen.getAllByRole("checkbox", { checked: false })).toHaveLength(3);
  await userEvent.click(lifts);
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await expect.poll(() => sent).toEqual({ ...off, share_lifts: true });
});

test("only the owner sees the owner's buttons", async () => {
  open();
  await screen.findByText("Bob");
  expect(screen.queryByRole("button", { name: "Remove Alice" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Make a new link" })).toBeNull();
  expect(screen.getByRole("button", { name: "Leave the group" })).toBeVisible();
});
