import { cleanup, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { ForgotPasswordPage } from "./ForgotPasswordPage";
import { ResetPasswordPage } from "./ResetPasswordPage";
import { LoginPage } from "./LoginPage";
import { WelcomePage } from "./WelcomePage";

test("asking for a link says the same for every address", async () => {
  server.use(
    http.post("*/auth/password-reset", () => HttpResponse.json(null, { status: 202 })),
  );
  show(<ForgotPasswordPage />);
  await userEvent.type(screen.getByLabelText("Email"), "who@example.com");
  await userEvent.click(screen.getByRole("button", { name: "Send me a link" }));
  expect(await screen.findByText(/If that email has an account/)).toBeVisible();
});

test("the secret from the link goes to the server, and an old one offers a new link", async () => {
  let sent: unknown;
  const error = { code: "link_expired", message: "This link has expired." };
  server.use(
    http.post("*/auth/password-reset/confirm", async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json({ error }, { status: 410 });
    }),
  );
  show(<ResetPasswordPage />, "/reset-password#abc");
  await userEvent.type(screen.getByLabelText(/New password/), "a much better one");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByRole("link", { name: "Get a new link" })).toBeVisible();
  expect(sent).toEqual({ token: "abc", password: "a much better one" });
});

test("Google's button shows only when the server knows Google", async () => {
  show(<LoginPage />, "/login?problem=google_use_password");
  expect(screen.getByRole("alert")).toHaveTextContent("already has an account");
  expect(screen.queryByText("Continue with Google")).toBeNull();
  cleanup();
  server.use(http.get("*/auth/options", () => HttpResponse.json({ google: true })));
  show(<LoginPage />);
  const link = await screen.findByRole("link", { name: "Continue with Google" });
  expect(link).toHaveAttribute("href", expect.stringContaining("/auth/google/start?timezone="));
});

test("welcome: two steps are saved, then comes the first quest", async () => {
  const sent: unknown[] = [];
  const me = { display_name: "Maya", timezone: "Asia/Kolkata", units: "kg" };
  server.use(
    http.get("*/me", () => HttpResponse.json(me)),
    http.patch("*/me", async ({ request }) => {
      sent.push(await request.json());
      return HttpResponse.json(me);
    }),
  );
  show(<WelcomePage />);
  await userEvent.click(await screen.findByRole("button", { name: "Next" }));
  await userEvent.click(await screen.findByLabelText("Screen time"));
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByRole("heading", { name: "Your first quest" })).toBeVisible();
  expect(sent).toEqual([
    { timezone: "Asia/Kolkata", units: "kg" },
    { money_stake_enabled: false, screen_time_stake_enabled: true },
  ]);
});
