import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, expect, test, vi } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { Reminders } from "./Reminders";

afterEach(() => vi.unstubAllGlobals());

const answer = (public_key: string | null) =>
  server.use(
    http.get("*/me/reminders", () =>
      HttpResponse.json({ public_key, devices: 0, remind_at: "20:00:00" }),
    ),
  );

test("a browser without push says what to do", async () => {
  answer("key");
  vi.spyOn(navigator, "userAgent", "get").mockReturnValue("iPhone");
  show(<Reminders />);
  expect(await screen.findByText(/Add to Home Screen/)).toBeVisible();
  vi.restoreAllMocks();
});

test("turning it on asks the person, then tells the server", async () => {
  answer("key");
  let device: object | null = null;
  const subscription = {
    endpoint: "https://fcm.googleapis.com/x",
    toJSON: () => ({ endpoint: "https://fcm.googleapis.com/x", keys: { p256dh: "p", auth: "a" } }),
  };
  const pushManager = {
    getSubscription: async () => device,
    subscribe: async () => (device = subscription),
  };
  vi.stubGlobal("PushManager", class {});
  vi.stubGlobal("Notification", { requestPermission: async () => "granted" });
  vi.stubGlobal("navigator", {
    userAgent: "Chrome",
    serviceWorker: { getRegistration: async () => ({ pushManager }) },
  });
  let sent: unknown;
  server.use(
    http.post("*/me/reminders/devices", async ({ request }) => {
      sent = await request.json();
      return new HttpResponse(null, { status: 204 });
    }),
  );
  show(<Reminders />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Turn on for this device" }),
  );
  expect(await screen.findByLabelText("Evening reminder at")).toHaveValue("20:00");
  expect(sent).toEqual({ endpoint: "https://fcm.googleapis.com/x", p256dh: "p", auth: "a" });
});
