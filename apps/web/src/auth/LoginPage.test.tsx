import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router";
import { expect, test } from "vitest";
import { server } from "../test/server";
import { LoginPage } from "./LoginPage";
import { safeNext } from "./RequireLogin";

function show() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("an empty form explains what is missing", async () => {
  show();
  await userEvent.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByText("Enter a valid email")).toBeInTheDocument();
  expect(screen.getByText("Enter your password")).toBeInTheDocument();
});

test("a wrong password shows the server's message", async () => {
  server.use(
    http.post("*/auth/login", () =>
      HttpResponse.json(
        {
          error: {
            code: "bad_credentials",
            message: "Email or password is incorrect",
          },
        },
        { status: 401 },
      ),
    ),
  );
  show();
  await userEvent.type(screen.getByLabelText("Email"), "a@example.com");
  await userEvent.type(screen.getByLabelText("Password"), "wrong");
  await userEvent.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByText("Email or password is incorrect")).toBeVisible();
});

test.each([
  ["/today", "/today"],
  ["/quests/1?tab=log", "/quests/1?tab=log"],
  ["//evil.example", "/today"],
  ["/\\evil.example", "/today"],
  ["https://evil.example", "/today"],
  [null, "/today"],
])("safeNext(%s) is %s", (raw, expected) => {
  expect(safeNext(raw)).toBe(expected);
});
