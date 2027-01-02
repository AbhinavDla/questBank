import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../api/client";
import { gymKey, type GymView, type NewSet } from "./api";
import { keepForLater } from "./waitingSets";

/** Shows a set before the server has answered. Gyms have bad Wi-Fi. */
export function useAddSet<Saved>(
  occurrenceId: string,
  save: (set: NewSet) => Promise<Saved>,
) {
  const queryClient = useQueryClient();
  const key = gymKey(occurrenceId);

  return useMutation({
    networkMode: "always", // without a connection too: then it waits on the phone
    mutationFn: async (set: NewSet & { id: string }) => {
      try {
        return await save(set);
      } catch (error) {
        if (error instanceof ApiError) throw error; // the server said no
        keepForLater({ ...set, occurrenceId });
        return null;
      }
    },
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
function withSet(view: GymView, added: NewSet & { id: string }): GymView {
  const { exercise_id, weight, reps } = added;
  const set = { id: `temp-${added.id}`, weight, reps };
  return {
    ...view,
    exercises: view.exercises.map((exercise) =>
      exercise.id === exercise_id
        ? { ...exercise, sets: [...exercise.sets, set] }
        : exercise,
    ),
  };
}
