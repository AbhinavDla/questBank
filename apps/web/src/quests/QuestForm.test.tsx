import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test, vi } from "vitest";
import { server } from "../test/server";
import { QuestForm } from "./QuestForm";

function show(onSaved = vi.fn()) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <QuestForm onSaved={onSaved} />
    </QueryClientProvider>,
  );
  return onSaved;
}

test("no day picked shows an error and sends nothing", async () => {
  show(); // any request would fail the test: no handler is set up
  await userEvent.type(screen.getByLabelText("Title"), "Gym");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("Pick at least one day")).toBeVisible();
});

test("sends the days as numbers, Monday first", async () => {
  let sent: unknown;
  server.use(
    http.post("*/quests", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json({}, { status: 201 });
    }),
  );
  const onSaved = show();
  await userEvent.type(screen.getByLabelText("Title"), "Gym");
  await userEvent.click(screen.getByLabelText("Mon"));
  await userEvent.click(screen.getByLabelText("Fri"));
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(onSaved).toHaveBeenCalled());
  expect(sent).toEqual({ title: "Gym", days_of_week: [1, 5] });
});
