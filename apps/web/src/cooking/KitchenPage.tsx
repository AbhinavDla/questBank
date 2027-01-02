import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { AddToList } from "./AddToList";

/** What to buy, and the recipes you liked. */
export function KitchenPage() {
  const recipes = useQuery({
    queryKey: ["recipes"],
    queryFn: async () => (await api.GET("/me/recipes")).data!,
  });
  return (
    <section>
      <h1>Kitchen</h1>
      <h2>Shopping list</h2>
      <ShoppingList />
      <h2>Saved recipes</h2>
      {recipes.isError && <p role="alert">{recipes.error.message}</p>}
      {recipes.data?.length === 0 && (
        <p>None yet. Open a recipe in a cooking task and save it.</p>
      )}
      <ul className="grid gap-3">
        {recipes.data?.map(({ id, recipe }) => (
          <li key={id} className="card">
            <details>
              <summary className="min-h-11 content-center font-medium">
                {recipe.title}
                <span className="text-muted font-normal">, {recipe.minutes} minutes</span>
              </summary>
              <ul className="my-3 list-disc pl-6">
                {recipe.ingredients.map((ingredient) => (
                  <li key={ingredient}>{ingredient}</li>
                ))}
              </ul>
              <AddToList items={recipe.ingredients} />
              <ol className="mt-3 grid list-decimal gap-2 pl-6">
                {recipe.steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}

function ShoppingList() {
  const queryClient = useQueryClient();
  const [item, setItem] = useState("");
  const key = ["shopping"];
  const refresh = () => queryClient.invalidateQueries({ queryKey: key });
  const list = useQuery({
    queryKey: key,
    queryFn: async () => (await api.GET("/me/shopping-list")).data!,
  });
  const add = useMutation({
    mutationFn: () => api.POST("/me/shopping-list", { body: { items: [item] } }),
    onSuccess: () => {
      setItem("");
      return refresh();
    },
  });
  const tick = useMutation({
    mutationFn: ({ id, bought }: { id: string; bought: boolean }) =>
      api.PATCH("/me/shopping-list/{item_id}", {
        params: { path: { item_id: id } },
        body: { bought },
      }),
    onSettled: refresh,
  });
  const clear = useMutation({
    mutationFn: () => api.DELETE("/me/shopping-list/bought"),
    onSettled: refresh,
  });
  const problem = list.error ?? add.error ?? tick.error ?? clear.error;
  return (
    <>
      {problem && <p role="alert">{problem.message}</p>}
      {list.data?.length === 0 && <p>Nothing to buy.</p>}
      <ul>
        {list.data?.map(({ id, item: name, ...saved }) => {
          // Shown at once, before the server has answered
          const now = tick.isPending && tick.variables.id === id;
          const bought = now ? tick.variables.bought : saved.bought;
          return (
          <li key={id}>
            <label className={bought ? "text-muted line-through" : ""}>
              <input
                type="checkbox"
                checked={bought}
                onChange={(event) => tick.mutate({ id, bought: event.target.checked })}
              />
              {name}
            </label>
          </li>
          );
        })}
      </ul>
      {list.data?.some(({ bought }) => bought) && (
        <button className="plain px-0" onClick={() => clear.mutate()}>
          Clear what I bought
        </button>
      )}
      <form
        className="mt-3"
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate();
        }}
      >
        <label>
          Something else
          <input
            required
            maxLength={120}
            value={item}
            onChange={(event) => setItem(event.target.value)}
          />
        </label>
        <button className="quiet" disabled={add.isPending}>
          Add
        </button>
      </form>
    </>
  );
}
