import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { gymKey, type GymView, type Template, type WorkoutChoice } from "./api";

type Props = {
  occurrenceId: string;
  view: GymView;
  onUse: (template: Template) => void;
};

/** Workouts with a name, like "Push A". */
export function Templates({ occurrenceId, view, onUse }: Props) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const refresh = () => queryClient.invalidateQueries({ queryKey: gymKey(occurrenceId) });
  const save = useMutation({
    mutationFn: () =>
      api.POST("/me/workout-templates", {
        body: {
          name,
          muscles: view.muscles as WorkoutChoice["muscles"],
          exercise_ids: view.exercises.map(({ id }) => id),
        },
      }),
    onSuccess: () => {
      setName("");
      return refresh();
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) =>
      api.DELETE("/me/workout-templates/{template_id}", {
        params: { path: { template_id: id } },
      }),
    onSettled: refresh,
  });
  return (
    <details className="mt-3">
      <summary className="min-h-11 content-center">Saved workouts</summary>
      <ul className="mb-3 grid gap-2">
        {view.templates.map((template) => (
          <li key={template.id} className="flex gap-2">
            <button className="quiet flex-1 text-left" onClick={() => onUse(template)}>
              {template.name}
              <span className="text-muted text-sm font-normal">
                , {template.exercise_ids.length} exercises
              </span>
            </button>
            <button
              className="plain"
              aria-label={`Delete ${template.name}`}
              onClick={() => remove.mutate(template.id)}
            >
              Delete
            </button>
          </li>
        ))}
      </ul>
      {view.exercises.length > 0 && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <label>
            Save today's exercises as
            <input
              required
              maxLength={40}
              placeholder="Push A"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </label>
          {save.isError && <p role="alert">{save.error.message}</p>}
          <button className="quiet" disabled={save.isPending}>
            Save workout
          </button>
        </form>
      )}
    </details>
  );
}
