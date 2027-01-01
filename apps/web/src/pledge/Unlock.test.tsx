import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { Unlock } from "./Unlock";
import type { Pledge } from "./useLedger";

const pledge = { id: "p", unlock: null } as Pledge;

test("it asks for a reason and the exact sentence", async () => {
  let sent: unknown;
  server.use(
    http.post("*/pledges/p/unlock-requests", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json({}, { status: 202 });
    }),
  );
  show(<Unlock pledge={pledge} />);
  await userEvent.click(screen.getByText("Emergency unlock"));
  const button = screen.getByRole("button", { name: "Start the waiting time" });
  await userEvent.type(screen.getByLabelText("Why?"), "I moved");
  const sentence = screen.getByLabelText(/^Type/);
  await userEvent.type(sentence, "I am choosing to give up on my goa");
  expect(button).toBeDisabled();
  await userEvent.type(sentence, "l");
  await userEvent.click(button);
  await expect.poll(() => sent).toEqual({
    reason: "I moved",
    sentence: "I am choosing to give up on my goal",
  });
});

test("while waiting, the first button keeps the pledge", () => {
  const unlock = { reason: "I moved", cooldown_ends_at: "2027-01-25T12:00:00Z" };
  show(<Unlock pledge={{ ...pledge, unlock }} />);
  expect(screen.getAllByRole("button")[0]).toHaveAccessibleName("Keep my pledge");
});
