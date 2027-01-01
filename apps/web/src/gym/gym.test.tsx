import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import type { ReactNode } from "react";
import { expect, test } from "vitest";
import { Helper } from "../helpers/Helper";
import { show } from "../test/render";
import { server } from "../test/server";
import { gymKey, type GymView, type NewSet } from "./api";
import { FormVideo } from "./FormVideo";
import type { Occurrence } from "../api/client";
import { useAddSet } from "./useAddSet";
import { describeSets, parseWeight } from "./weights";

const curl = {
  id: "curl",
  name: "Barbell curl",
  muscle: "arms",
  equipment: "barbell",
  cues: ["Elbows stay at your sides"],
  youtube_id: null,
  last_on: "2027-01-05",
  last: [12, 12, 12].map((reps) => ({ weight: 70, reps })),
  target: { weight: 75, reps: 8 },
  sets: [],
};
const view: GymView = {
  kind: "gym",
  unit: "lb",
  muscles: ["arms"],
  forgiven: [],
  source: "repeat",
  repeats: "2027-01-05",
  exercises: [curl],
};

test("last time's numbers, and the set for today is one tap", async () => {
  let sent: unknown;
  server.use(
    http.get("*/occurrences/o/helper", () => HttpResponse.json(view)),
    http.post("*/occurrences/o/sets", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json(
        { id: "s", weight: 75, reps: 8, new_record: true },
        { status: 201 },
      );
    }),
  );
  show(<Helper occurrence={{ id: "o" } as Occurrence} />);
  expect(await screen.findByText(/70 lb × 12, 12, 12/)).toBeVisible();
  expect(screen.getByText(/Try 75 lb today/)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Add set" }));
  expect(await screen.findByText("New record!")).toBeVisible();
  expect(sent).toEqual({ exercise_id: "curl", weight: 75, reps: 8 });
  expect(screen.getByRole("timer")).toHaveTextContent(/Rest 1:/);
});

test("nonsense in the weight field stays on the phone", async () => {
  server.use(http.get("*/occurrences/o/helper", () => HttpResponse.json(view)));
  show(<Helper occurrence={{ id: "o" } as Occurrence} />);
  const weight = await screen.findByLabelText(/weight in lb/);
  await userEvent.clear(weight);
  await userEvent.type(weight, "-5");
  await userEvent.click(screen.getByRole("button", { name: "Add set" }));
  expect(screen.getByRole("alert")).toHaveTextContent("1 to 100 reps");
});

test("a failed save takes the set back out", async () => {
  const client = new QueryClient();
  client.setQueryData(gymKey("o"), view);
  const count = () =>
    client.getQueryData<GymView>(gymKey("o"))!.exercises[0].sets.length;
  let fail = () => {};
  const save = (_set: NewSet) =>
    new Promise<void>((_, reject) => (fail = () => reject(new Error("offline"))));
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const { result } = renderHook(() => useAddSet("o", save), { wrapper });

  act(() => result.current.mutate({ exercise_id: "curl", weight: 75, reps: 8 }));
  await waitFor(() => expect(count()).toBe(1)); // there before any answer
  act(() => fail());
  await waitFor(() => expect(count()).toBe(0));
});

test("YouTube loads only after a tap", async () => {
  render(<FormVideo name="Bench press" youtubeId="abcdefghijk" cues={[]} />);
  await userEvent.click(screen.getByText("How to do it"));
  expect(screen.queryByTitle("Bench press video")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: /Play/ }));
  expect(screen.getByTitle("Bench press video")).toBeInTheDocument();
});

test.each([
  ["72.5", 72.5],
  ["72,5", 72.5],
  ["0", 0],
  ["-5", null],
  ["ten", null],
  ["", null],
])("the weight %j is %j", (text, weight) => {
  expect(parseWeight(text)).toBe(weight);
});

test("sets in words", () => {
  const sets = [
    { weight: 70, reps: 12 },
    { weight: 70, reps: 10 },
    { weight: 75, reps: 6 },
  ];
  expect(describeSets(sets, "lb")).toBe("70 lb × 12, 10, 75 lb × 6");
});
