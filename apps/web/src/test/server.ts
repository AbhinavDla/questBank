import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

// Any request without a handler fails the test. The guess is asked for while
// typing, so it gets a harmless default here.
export const server = setupServer(
  http.get("*/task-types/detect", () =>
    HttpResponse.json({
      task_type: "gym",
      verification_method: "photo",
      target_count: null,
    }),
  ),
);
