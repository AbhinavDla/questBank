import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { CookMode } from "./CookMode";

type Schemas = components["schemas"];
type View = Schemas["CookingView"];
export type Recipe = Schemas["Recipe"];

export function CookingHelper({ occurrenceId, view }: { occurrenceId: string; view: View }) {
  const queryClient = useQueryClient();
  const key = ["helper", occurrenceId];
  const ai = useMe().data?.ai_enabled ?? false;
  const [cooking, setCooking] = useState<Recipe>();
  const [quiz, setQuiz] = useState(view.quiz ?? { craving: "", minutes: 30, fridge: "" });

  const ask = useMutation({
    mutationFn: async (again: boolean) =>
      (
        await api.POST("/occurrences/{occurrence_id}/recipes", {
          params: { path: { occurrence_id: occurrenceId } },
          body: { ...quiz, again },
        })
      ).data!,
    onSuccess: (next) => queryClient.setQueryData(key, next),
  });
  const save = useMutation({
    mutationFn: async (recipe: Recipe) => {
      const saved = view.saved.find((s) => s.recipe.title === recipe.title);
      if (!saved) return api.POST("/me/recipes", { body: recipe });
      const params = { path: { recipe_id: saved.id } };
      return api.DELETE("/me/recipes/{recipe_id}", { params });
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: key }),
        queryClient.invalidateQueries({ queryKey: ["recipes"] }),
      ]),
  });
  const isSaved = (recipe: Recipe) =>
    view.saved.some((saved) => saved.recipe.title === recipe.title);

  if (cooking) {
    return (
      <CookMode
        recipe={cooking}
        saved={isSaved(cooking)}
        onSave={() => save.mutate(cooking)}
        onClose={() => setCooking(undefined)}
      />
    );
  }
  const list = (recipes: Recipe[]) => <Recipes recipes={recipes} onPick={setCooking} />;
  return (
    <section className="grid gap-4">
      {ai && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            ask.mutate(false);
          }}
        >
          <label>
            What do you feel like?
            <input
              value={quiz.craving}
              maxLength={60}
              placeholder="Something spicy"
              onChange={(e) => setQuiz({ ...quiz, craving: e.target.value })}
            />
          </label>
          <label>
            Time
            <select
              value={quiz.minutes}
              onChange={(e) => setQuiz({ ...quiz, minutes: Number(e.target.value) })}
            >
              {[15, 30, 45, 60, 90].map((minutes) => (
                <option key={minutes} value={minutes}>
                  Up to {minutes} minutes
                </option>
              ))}
            </select>
          </label>
          <label>
            What's in the fridge?
            <input
              value={quiz.fridge}
              maxLength={200}
              placeholder="Chicken, rice, a pepper"
              onChange={(e) => setQuiz({ ...quiz, fridge: e.target.value })}
            />
          </label>
          {view.diet.length > 0 && (
            <p className="text-muted text-sm">
              We keep to your profile: {view.diet.join(", ").replaceAll("_", "-")}.
            </p>
          )}
          {ask.isError && <p role="alert">{ask.error.message}</p>}
          <button disabled={ask.isPending}>
            {ask.isPending ? "Finding recipes…" : "Find 3 recipes"}
          </button>
        </form>
      )}
      {view.sorry && (
        <p role="alert">Couldn't get custom ideas. Here are some favorites.</p>
      )}
      {view.ideas.length > 0 && (
        <div>
          <h2 className="mt-0">Ideas for you</h2>
          {list(view.ideas)}
          <p className="text-muted mt-2 text-sm">
            Written by AI. With an allergy, check every ingredient yourself.
          </p>
          <button
            className="quiet mt-2"
            disabled={ask.isPending}
            onClick={() => ask.mutate(true)}
          >
            Other ideas
          </button>
        </div>
      )}
      {view.saved.length > 0 && (
        <div>
          <h2 className="mt-0">Saved</h2>
          {list(view.saved.map((saved) => saved.recipe))}
        </div>
      )}
      <div>
        <h2 className="mt-0">Quick favorites</h2>
        {list(view.quick_picks)}
      </div>
      <Link to="/kitchen">Shopping list and saved recipes</Link>
    </section>
  );
}

function Recipes(props: { recipes: Recipe[]; onPick: (recipe: Recipe) => void }) {
  return (
    <ul className="grid gap-3">
      {props.recipes.map((recipe) => (
        <li key={recipe.title}>
          <button
            className="quiet w-full py-3 text-left"
            onClick={() => props.onPick(recipe)}
          >
            {recipe.title}
            <span className="text-muted block text-sm font-normal">
              {recipe.minutes} minutes. {recipe.why_it_fits}
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
