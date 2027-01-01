import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import type { Occurrence } from "../api/client";
import { show } from "../test/render";
import { server } from "../test/server";
import { Helper } from "./Helper";

const task = { id: "o", quest_id: "q", verification_method: "honor" } as Occurrence;
const open = (view: object, ai = true) => {
  server.use(
    http.get("*/occurrences/o/helper", () => HttpResponse.json(view)),
    http.get("*/me", () => HttpResponse.json({ ai_enabled: ai })),
  );
  show(<Helper occurrence={task} />);
};

const internships = {
  kind: "internships",
  target: 2,
  count: 1,
  done: false,
  applications: [],
  sources: [
    { name: "Everybody", about: "", url: "https://a.example", roles: [] },
    { name: "Designers", about: "", url: "https://b.example", roles: ["design"] },
  ],
};

test("a logged application moves the counter", async () => {
  server.use(
    http.post("*/occurrences/o/applications", () =>
      HttpResponse.json({ ...internships, count: 2, done: true }, { status: 201 }),
    ),
  );
  open(internships);
  expect(await screen.findByText("1 / 2 today")).toBeVisible();
  await userEvent.type(screen.getByLabelText(/Link/), "https://jobs.example/1");
  await userEvent.type(screen.getByLabelText("Company"), "Stripe");
  await userEvent.type(screen.getByLabelText("Role"), "Intern");
  await userEvent.click(screen.getByRole("button", { name: "I applied" }));
  expect(await screen.findByText("2 / 2 today")).toBeVisible();
  expect(screen.getByLabelText("Company")).toHaveValue("");
});

test("a role filter keeps the places that fit everybody", async () => {
  open(internships);
  await userEvent.selectOptions(await screen.findByLabelText("Kind of role"), "data");
  expect(screen.getByText("Everybody")).toBeVisible();
  expect(screen.queryByText("Designers")).toBeNull();
});

const soup = {
  title: "Soup",
  minutes: 20,
  ingredients: ["1 onion"],
  steps: ["Cook it."],
  why_it_fits: "Fast",
};
const cooking = {
  kind: "cooking",
  diet: ["nut_free"],
  quiz: null,
  ideas: [],
  sorry: false,
  quick_picks: [soup],
  saved: [],
};

test("when Claude can't help, favorites are still there", async () => {
  server.use(
    http.post("*/occurrences/o/recipes", () =>
      HttpResponse.json({ ...cooking, sorry: true }),
    ),
  );
  open(cooking);
  await userEvent.click(await screen.findByRole("button", { name: "Find 3 recipes" }));
  expect(await screen.findByText(/Couldn't get custom ideas/)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: /^Soup/ }));
  expect(screen.getByText("Cook it.")).toBeVisible();
});

const plan = {
  kind: "general",
  tips: ["Start small."],
  plan: {
    steps: [{ text: "Tune it", done: false }],
    links: [{ title: "Guide", url: "https://a.example/x" }],
    proof: "timer",
    proof_reason: "It's practice",
  },
};

test("a ticked step is saved", async () => {
  let sent: unknown;
  server.use(
    http.patch("*/occurrences/o/plan/steps/0", async ({ request }) => {
      sent = await request.json();
      const steps = [{ text: "Tune it", done: true }];
      return HttpResponse.json({ ...plan, plan: { ...plan.plan, steps } });
    }),
  );
  open(plan);
  await userEvent.click(await screen.findByLabelText("Tune it"));
  await expect.poll(() => screen.getByLabelText("Tune it")).toBeChecked();
  expect(sent).toEqual({ done: true });
  expect(screen.getByText("(a.example)")).toBeVisible();
  expect(screen.getByText(/Timer might be a better proof/)).toBeVisible();
});

test("without AI, there are tips and no button", async () => {
  open({ ...plan, plan: null }, false);
  expect(await screen.findByText("Start small.")).toBeVisible();
  expect(screen.queryByRole("button")).toBeNull();
});
