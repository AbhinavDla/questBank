import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { History } from "./History";

const row = (id: string, description: string) => ({
  id,
  description,
  created_at: "2027-01-16T12:00:00Z",
  entries: [
    { account: "external", amount_cents: -100 },
    { account: "wallet", amount_cents: 100 },
  ],
});

test("older rows come when you ask for them", async () => {
  server.use(
    http.get("*/ledger/transactions", ({ request }) => {
      const cursor = new URL(request.url).searchParams.get("cursor");
      return HttpResponse.json(
        cursor === "older"
          ? { items: [row("1", "First")], next_cursor: null }
          : { items: [row("2", "Second")], next_cursor: "older" },
      );
    }),
  );
  show(<History />);
  await userEvent.click(await screen.findByRole("button", { name: "Show more" }));
  expect(await screen.findByText("First")).toBeVisible();
  expect(screen.getByText("Second")).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
