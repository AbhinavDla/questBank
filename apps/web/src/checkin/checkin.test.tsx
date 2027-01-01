import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { HonorCheckIn } from "./HonorCheckIn";
import { clock, TimerCheckIn } from "./TimerCheckIn";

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

test.each([
  [30, true],
  [0, false],
])("with %i minutes to go, Finish is disabled: %s", async (minutes, disabled) => {
  server.use(
    http.post("*/occurrences/1/timer", () =>
      HttpResponse.json({ started_at: new Date().toISOString(), minutes, minutes_with_makeup: minutes }),
    ),
  );
  show(<TimerCheckIn occurrenceId="1" />);
  await userEvent.click(screen.getByRole("button", { name: "Start the timer" }));
  const finish = await screen.findByRole("button", { name: "Finish" });
  await waitFor(() => expect((finish as HTMLButtonElement).disabled).toBe(disabled));
});

test("the clock shows minutes and seconds", () => {
  expect([clock(1800), clock(65), clock(0)]).toEqual(["30:00", "1:05", "0:00"]);
});
