import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { PhotoCheckIn } from "./PhotoCheckIn";

const screenUnderTest = <PhotoCheckIn questId="q" occurrenceId="o" />;
const calibrated = (at: string | null) =>
  server.use(
    http.get("*/quests/q/calibration", () => HttpResponse.json({ calibrated_at: at })),
  );
const code = (seconds: number) =>
  server.use(
    http.post("*/verifications/challenges", () =>
      HttpResponse.json({
        id: "c",
        code: "K7Q2",
        instruction: "Make a thumbs up next to the code",
        expires_in_seconds: seconds,
      }),
    ),
  );

const tries = (...attempts: object[]) =>
  server.use(
    http.get("*/occurrences/o/verifications", () => HttpResponse.json(attempts)),
  );

// jsdom has no camera and no GPS. The real thing is tested in e2e/photo.spec.ts.
beforeEach(() => {
  tries();
  vi.stubGlobal("navigator", {
    ...navigator,
    userAgent: "test",
    mediaDevices: { getUserMedia: () => Promise.reject(new DOMException("", "NotAllowedError")) },
    geolocation: { getCurrentPosition: () => {} },
  });
  return () => vi.unstubAllGlobals();
});

test("the first time, it asks for a photo of the place", async () => {
  calibrated(null);
  show(screenUnderTest);
  await userEvent.click(await screen.findByRole("button", { name: "Open the camera" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Camera access is off");
});

test("the code comes with its instruction and the time left", async () => {
  calibrated("2027-01-20T09:00:00Z");
  code(120);
  show(screenUnderTest);
  await userEvent.click(await screen.findByRole("button", { name: "Get my code" }));
  expect(await screen.findByText("K7Q2")).toBeVisible();
  expect(screen.getByText(/thumbs up/)).toBeVisible();
  expect(screen.getByText("120 seconds left")).toBeVisible();
});

test("an expired code offers a new one", async () => {
  calibrated("2027-01-20T09:00:00Z");
  code(0);
  show(screenUnderTest);
  await userEvent.click(await screen.findByRole("button", { name: "Get my code" }));
  expect(await screen.findByRole("button", { name: "Get a new code" })).toBeVisible();
});

test("a photo that's still being checked survives a reload", async () => {
  calibrated("2027-01-20T09:00:00Z");
  tries({ id: "v", status: "checking", reasons: [], created_at: "2027-01-20T09:00:00Z" });
  show(screenUnderTest);
  expect(await screen.findByText("Checking your photo…")).toBeVisible();
  tries(); // answered
  const again = { timeout: 3000 };
  expect(await screen.findByRole("button", { name: "Get my code" }, again)).toBeVisible();
});

test("a new place waits a day, and says so", async () => {
  server.use(
    http.get("*/quests/q/calibration", () =>
      HttpResponse.json({
        calibrated_at: "2027-01-01T12:00:00Z",
        next_from: "2027-01-08T12:00:00Z",
      }),
    ),
  );
  show(screenUnderTest);
  expect(await screen.findByText(/Your new place counts from Friday/)).toBeVisible();
});
