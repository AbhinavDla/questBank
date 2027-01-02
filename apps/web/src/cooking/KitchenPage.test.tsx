import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, test } from "vitest";
import { show } from "../test/render";
import { server } from "../test/server";
import { KitchenPage } from "./KitchenPage";

test("a saved recipe fills the shopping list", async () => {
  let list = [{ id: "1", item: "Salt", bought: false }];
  const recipe = {
    title: "Omelette",
    minutes: 15,
    ingredients: ["3 eggs"],
    steps: ["Beat the eggs."],
    why_it_fits: "",
  };
  server.use(
    http.get("*/me/recipes", () => HttpResponse.json([{ id: "r", recipe }])),
    http.get("*/me/shopping-list", () => HttpResponse.json(list)),
    http.post("*/me/shopping-list", async ({ request }) => {
      const { items } = (await request.json()) as { items: string[] };
      list = [...list, { id: "2", item: items[0], bought: false }];
      return HttpResponse.json(list);
    }),
    http.patch("*/me/shopping-list/1", () => {
      list = [{ ...list[0], bought: true }, ...list.slice(1)];
      return HttpResponse.json(list[0]);
    }),
  );
  show(<KitchenPage />);
  await userEvent.click(await screen.findByText(/Omelette/));
  await userEvent.click(screen.getByRole("button", { name: /Add these/ }));
  expect(await screen.findByRole("checkbox", { name: "3 eggs" })).toBeVisible();
  const salt = screen.getByRole("checkbox", { name: "Salt" });
  await userEvent.click(salt);
  await waitFor(() => expect(salt).toBeChecked());
  expect(screen.getByRole("button", { name: "Clear what I bought" })).toBeVisible();
});
