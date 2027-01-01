import { useMutation, useQueryClient } from "@tanstack/react-query";
import { gymKey, type GymView, type NewSet } from "./api";

/** Shows a set before the server has answered. Gyms have bad Wi-Fi. */
export function useAddSet<Saved>(
  occurrenceId: string,
  save: (set: NewSet) => Promise<Saved>,
) {
  const queryClient = useQueryClient();
  const key = gymKey(occurrenceId);

  return useMutation({
    mutationFn: save,
    onMutate: async (set) => {
      await queryClient.cancelQueries({ queryKey: key }); // a late reply must not win
      const before = queryClient.getQueryData<GymView>(key);
      queryClient.setQueryData<GymView>(key, (view) => view && withSet(view, set));
      return { before };
    },
    onError: (_error, _set, context) =>
      queryClient.setQueryData(key, context?.before), // put it back
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  });
}

/** A copy with one more set. React only notices new objects, never changed ones. */
function withSet(view: GymView, { exercise_id, weight, reps }: NewSet): GymView {
  const set = { id: `temp-${crypto.randomUUID()}`, weight, reps };
  return {
    ...view,
    exercises: view.exercises.map((exercise) =>
      exercise.id === exercise_id
        ? { ...exercise, sets: [...exercise.sets, set] }
        : exercise,
    ),
  };
}
