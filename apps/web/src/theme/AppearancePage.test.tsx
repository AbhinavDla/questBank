import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { AppearancePage } from "./AppearancePage";
import { useAccountLook } from "./useTheme";

function App() {
  useAccountLook();
  return <AppearancePage />;
}

test("a theme is tried in a box, and repaints the page only when applied", async () => {
  let me = { theme_preset: "default", theme_mode: "system", density: "comfortable" };
  server.use(
    http.get("*/me", () => HttpResponse.json(me)),
    http.patch("*/me", async ({ request }) => {
      me = { ...me, ...((await request.json()) as object) };
      return HttpResponse.json(me);
    }),
  );
  show(<App />);
  const page = document.documentElement.dataset;
  await userEvent.click(await screen.findByRole("button", { name: "Forest" }));
  expect(screen.getByLabelText("Preview of Forest")).toHaveAttribute("data-theme", "forest");
  expect(page.theme).toBe("default");
  await userEvent.click(screen.getByRole("button", { name: "Apply" }));
  await expect.poll(() => page.theme).toBe("forest");
  expect(JSON.parse(localStorage.getItem("look")!).theme).toBe("forest");
  await userEvent.click(screen.getByLabelText("Dark"));
  await expect.poll(() => page.mode).toBe("dark");
});
