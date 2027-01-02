import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { formatCents, parseDollars } from "./money";
import { PledgeForm } from "./PledgeForm";

beforeEach(() =>
  server.use(
    http.get("*/quests", () =>
      HttpResponse.json({
        items: [
          { id: "a", title: "Study" },
          { id: "b", title: "Read", verification_method: "honor" },
        ],
        next_cursor: null,
      }),
    ),
    http.post("*/pledges/preview", () =>
      HttpResponse.json({ total_cents: 6000, shares: [] }),
    ),
  ),
);

async function fillIn() {
  await userEvent.type(screen.getByLabelText("Amount in dollars"), "60");
  await userEvent.type(screen.getByLabelText("First day"), "2027-01-11");
  await userEvent.type(screen.getByLabelText("Last day"), "2027-01-17");
}

test.each([
  ["60", 6000],
  ["$60.5", 6050],
  ["19.99", 1999],
  ["0", null],
  ["1e3", null],
  ["-5", null],
  ["12.345", null],
])("parseDollars(%s) is %s", (text, cents) => {
  expect(parseDollars(text)).toBe(cents);
});

test("cents are shown as dollars", () => {
  expect(formatCents(123456)).toBe("$1,234.56");
});

test("a retry after a failure sends the same key", async () => {
  const keys: (string | null)[] = [];
  server.use(
    http.post("*/pledges", ({ request }) => {
      keys.push(request.headers.get("Idempotency-Key"));
      const error = { code: "internal_error", message: "Something broke" };
      return keys.length === 1
        ? HttpResponse.json({ error }, { status: 500 })
        : HttpResponse.json({}, { status: 201 });
    }),
  );
  show(<PledgeForm />);
  await screen.findByLabelText("Read");
  await fillIn();
  expect(screen.getByRole("button", { name: "Lock it" })).toBeDisabled();
  await userEvent.click(screen.getByLabelText(/on the honor system: Read/));
  await userEvent.click(screen.getByRole("button", { name: "Lock it" }));
  expect(await screen.findByText("Something broke")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Lock it" }));
  expect(await screen.findByText(/Locked/)).toBeVisible();
  expect(keys[0]).toBeTruthy();
  expect(keys[1]).toBe(keys[0]);
});

test("sends the chosen quests, and only weights that differ", async () => {
  let sent: unknown;
  server.use(
    http.post("*/pledges", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json({}, { status: 201 });
    }),
  );
  show(<PledgeForm />);
  await userEvent.click(await screen.findByLabelText("Read"));
  await userEvent.selectOptions(screen.getByLabelText("Weight of Study"), "2");
  await fillIn();
  await userEvent.click(screen.getByRole("button", { name: "Lock it" }));
  expect(await screen.findByText(/Locked/)).toBeVisible();
  expect(sent).toMatchObject({ money_cents: 6000, quest_ids: ["a"], weights: { a: 2 } });
});
