import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { YourData } from "./YourData";

test("a refused deletion says why, and keeps you here", async () => {
  server.use(
    http.post("*/me/delete", async ({ request }) => {
      expect(await request.json()).toEqual({ password: "my password" });
      const error = { code: "active_pledge", message: "Finish or unlock your pledge" };
      return HttpResponse.json({ error }, { status: 409 });
    }),
  );
  show(<YourData />);
  await userEvent.click(screen.getByText("Delete my account"));
  await userEvent.type(screen.getByLabelText("Your password"), "my password");
  await userEvent.click(screen.getByRole("button", { name: "Delete it for good" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Finish or unlock");
});
