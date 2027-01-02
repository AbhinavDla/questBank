import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { components } from "../api/schema";

type Schemas = components["schemas"];
export type GymView = Schemas["GymView"];
export type Planned = Schemas["PlannedExercise"];
export type Exercise = Schemas["ExerciseOut"];
export type WorkoutChoice = Schemas["WorkoutIn"];
export type Template = Schemas["TemplateOut"];
export type NewSet = Schemas["SetIn"];
export type Muscle = WorkoutChoice["muscles"][number];

export const MUSCLES: Muscle[] = ["chest", "back", "shoulders", "arms", "legs", "core"];

/** The whole gym screen is one answer, so it has one place in the cache. */
export const gymKey = (occurrenceId: string) => ["helper", occurrenceId];

const at = (occurrenceId: string) => ({
  params: { path: { occurrence_id: occurrenceId } },
});

/** Other muscles, other exercises, or a fresh plan. */
export function useChooseWorkout(occurrenceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: Partial<WorkoutChoice>) =>
      (
        await api.PUT("/occurrences/{occurrence_id}/workout", {
          ...at(occurrenceId),
          body: body as WorkoutChoice,
        })
      ).data!,
    onSuccess: (view) => queryClient.setQueryData(gymKey(occurrenceId), view),
  });
}

export const saveSet = (occurrenceId: string) => async (set: NewSet) =>
  (
    await api.POST("/occurrences/{occurrence_id}/sets", {
      ...at(occurrenceId),
      body: set,
    })
  ).data!;
