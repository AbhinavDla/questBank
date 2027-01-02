import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { HonorCheckIn } from "./HonorCheckIn";
import { clock, TimerCheckIn } from "./TimerCheckIn";

// jsdom has no camera
beforeEach(() => {
  const getUserMedia = () => Promise.reject(new DOMException("", "NotFoundError"));
  vi.stubGlobal("navigator", { ...navigator, mediaDevices: { getUserMedia } });
  return () => vi.unstubAllGlobals();
});

test("a refused sentence shows the server's reason", async () => {
  const error = { code: "verification_rejected", message: "Write one full sentence" };
  server.use(
    http.post("*/occurrences/1/honor", () =>
      HttpResponse.json({ error }, { status: 422 }),
    ),
  );
  show(<HonorCheckIn occurrenceId="1" />);
  await userEvent.type(screen.getByLabelText("What did you do?"), "done");
  await userEvent.click(screen.getByRole("button", { name: "Mark done" }));
  expect(await screen.findByText("Write one full sentence")).toBeVisible();
});

const timing = (change: object) =>
  HttpResponse.json({
    counted_seconds: 0,
    minutes: 30,
    minutes_with_makeup: 30,
    photo_in_seconds: null,
    ...change,
  });

test.each([
  ["time to go", { counted_seconds: 60 }, true],
  ["all the time", { counted_seconds: 1800 }, false],
  ["a photo to take", { counted_seconds: 1800, photo_in_seconds: 60 }, true],
])("with %s, Finish is disabled or not", async (_, state, disabled) => {
  server.use(http.post("*/occurrences/1/timer", () => timing(state)));
  show(<TimerCheckIn occurrenceId="1" />);
  await userEvent.click(screen.getByRole("button", { name: "Start the timer" }));
  const finish = await screen.findByRole("button", { name: "Finish" });
  await waitFor(() => expect((finish as HTMLButtonElement).disabled).toBe(disabled));
});

test("a missed photo ends the run and says why", async () => {
  const error = { code: "photo_missed", message: "You didn't take the photo in time" };
  server.use(
    http.post("*/occurrences/1/timer", () => HttpResponse.json({ error }, { status: 409 })),
  );
  show(<TimerCheckIn occurrenceId="1" />);
  await userEvent.click(screen.getByRole("button", { name: "Start the timer" }));
  expect(await screen.findByText("You didn't take the photo in time")).toBeVisible();
  expect(screen.getByRole("button", { name: "Start the timer" })).toBeVisible();
});

test("the clock shows minutes and seconds", () => {
  expect([clock(1800), clock(65), clock(0)]).toEqual(["30:00", "1:05", "0:00"]);
});
