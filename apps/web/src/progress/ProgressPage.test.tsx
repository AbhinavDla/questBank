import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { MoneySplit } from "./MoneySplit";
import { ProgressPage } from "./ProgressPage";

const ledger = {
  wallet: 0,
  locked: 5143,
  at_risk: 857,
  earned_back: 0,
  forfeited: 0,
  rollover_pending: 0,
};

test("the numbers are text, and the next step is clear", async () => {
  server.use(
    http.get("*/me", () => HttpResponse.json({ money_stake_enabled: true })),
    http.get("*/ledger/summary", () => HttpResponse.json(ledger)),
    http.get("*/me/stats", () =>
      HttpResponse.json({
        week_percent: null,
        month: { percent: 99, current_streak: 1, best_streak: 4 },
        earned_back: 0,
        forfeited: 0,
      }),
    ),
    http.get("*/calendar", () =>
      HttpResponse.json([
        { quest_id: "q", title: "Meditate", day: "2027-01-11", status: "recovered" },
      ]),
    ),
  );
  show(<ProgressPage />);
  expect(await screen.findByText("1 day")).toBeVisible();
  expect(screen.getByText("Not yet")).toBeVisible();
  expect(await screen.findByText(/\$8\.57 is on hold/)).toBeVisible();
  expect(await screen.findByText("Made up")).toBeVisible();
});

test("no pledge means no division by zero", () => {
  show(<MoneySplit ledger={{ ...ledger, locked: 0, at_risk: 0 }} />);
  expect(screen.getByText("No pledge yet.")).toBeVisible();
});
