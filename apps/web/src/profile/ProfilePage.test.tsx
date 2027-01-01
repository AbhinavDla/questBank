import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router";
import { expect, test } from "vitest";
import { server } from "../test/server";
import { ProfilePage } from "./ProfilePage";

const user = {
  display_name: "Maya",
  timezone: "Asia/Kolkata",
  units: "kg",
  week_start: 1,
  equipment: ["barbell"],
  diet_prefs: [],
  money_stake_enabled: true,
};

test("saving sends the whole form, with the changed boxes", async () => {
  let sent: unknown;
  server.use(
    http.get("*/me", () => HttpResponse.json(user)),
    http.patch("*/me", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json(user);
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <ProfilePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await userEvent.click(await screen.findByLabelText("cables"));
  await userEvent.click(screen.getByLabelText("barbell"));
  await userEvent.selectOptions(screen.getByLabelText("Weights in"), "lb");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("Saved")).toBeVisible();
  expect(sent).toEqual({ ...user, units: "lb", equipment: ["cables"] });
});
