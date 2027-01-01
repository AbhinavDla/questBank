import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { useDebounced } from "../quests/useDebounced";
import { MUSCLES, type Exercise, type Muscle } from "./api";

const EQUIPMENT = ["barbell", "dumbbells", "machines", "cables", "bodyweight"] as const;

/** Find an exercise, or add one that only you can see. */
export function ExercisePicker(props: {
  muscle?: string;
  not: string[];
  onPick: (exercise: Exercise) => void;
  onClose: () => void;
}) {
  const [text, setText] = useState("");
  const q = useDebounced(text.trim());
  const found = useQuery({
    queryKey: ["exercises", props.muscle, q],
    queryFn: async () =>
      (
        await api.GET("/exercises", {
          // While searching, every muscle counts
          params: { query: { q, muscle: q ? undefined : (props.muscle as Muscle) } },
        })
      ).data!,
  });
  const choices = found.data?.filter((exercise) => !props.not.includes(exercise.id));
  return (
    <div className="card mt-3 grid gap-3">
      <label>
        Search all exercises
        <input
          value={text}
          maxLength={60}
          placeholder="Cable fly"
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      {found.isError && <p role="alert">{found.error.message}</p>}
      <ul className="grid max-h-72 gap-2 overflow-y-auto">
        {choices?.map((exercise) => (
          <li key={exercise.id}>
            <button
              className="quiet w-full text-left"
              onClick={() => props.onPick(exercise)}
            >
              {exercise.name}
              <span className="text-muted text-sm"> ({exercise.equipment})</span>
            </button>
          </li>
        ))}
      </ul>
      {choices?.length === 0 && q.length >= 2 && (
        <OwnExercise name={q} muscle={props.muscle} onCreated={props.onPick} />
      )}
      <button className="plain" onClick={props.onClose}>
        Close
      </button>
    </div>
  );
}

function OwnExercise(props: {
  name: string;
  muscle?: string;
  onCreated: (exercise: Exercise) => void;
}) {
  const [muscle, setMuscle] = useState((props.muscle ?? "chest") as Muscle);
  const [equipment, setEquipment] = useState<(typeof EQUIPMENT)[number]>("dumbbells");
  const queryClient = useQueryClient();
  const create = useMutation({
    mutationFn: async () =>
      (await api.POST("/exercises", { body: { name: props.name, muscle, equipment } }))
        .data!,
    onSuccess: (exercise) => {
      props.onCreated(exercise);
      return queryClient.invalidateQueries({ queryKey: ["exercises"] });
    },
  });
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        create.mutate();
      }}
    >
      <p>Nothing found. Add "{props.name}" as your own exercise?</p>
      <label>
        Muscle
        <select value={muscle} onChange={(e) => setMuscle(e.target.value as Muscle)}>
          {MUSCLES.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <label>
        Equipment
        <select
          value={equipment}
          onChange={(e) => setEquipment(e.target.value as typeof equipment)}
        >
          {EQUIPMENT.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      {create.isError && <p role="alert">{create.error.message}</p>}
      <button disabled={create.isPending}>Add it</button>
    </form>
  );
}
