import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

// Any request without a handler fails the test. The guess is asked for while
// typing, so it gets a harmless default here.
export const server = setupServer(
  http.get("*/me/reminders", () =>
    HttpResponse.json({ public_key: null, devices: 0, remind_at: "20:00:00" }),
  ),
  http.get("*/auth/options", () => HttpResponse.json({ google: false })),
  http.get("*/me/connections", () =>
    HttpResponse.json({
      google_available: false,
      google_email: null,
      calendar_connected: false,
    }),
  ),
  http.get("*/task-types/detect", () =>
    HttpResponse.json({
      task_type: "gym",
      verification_method: "photo",
      target_count: null,
    }),
  ),
);
