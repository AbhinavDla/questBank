import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { gymKey, saveSet, type Exercise, type Planned } from "./api";
import { ExercisePicker } from "./ExercisePicker";
import { FormVideo } from "./FormVideo";
import { SetForm } from "./SetForm";
import { useAddSet } from "./useAddSet";
import { describeSets, hint, shortDate } from "./weights";

type Props = {
  occurrenceId: string;
  exercise: Planned;
  unit: string;
  planned: string[];
  onSet: () => void;
  onSwap: (next: Exercise) => void;
};

export function ExerciseCard(props: Props) {
  const { exercise, unit, occurrenceId } = props;
  const [swapping, setSwapping] = useState(false);
  const add = useAddSet(occurrenceId, saveSet(occurrenceId));
  const { last, target, sets } = exercise;
  return (
    <li className="card grid gap-3">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-semibold">{exercise.name}</h3>
        {sets.length === 0 && (
          <button
            className="plain -my-2 px-0"
            aria-label={`Swap ${exercise.name}`}
            onClick={() => setSwapping(!swapping)}
          >
            Swap
          </button>
        )}
      </div>
      {last.length > 0 && target && (
        <p className="text-sm">
          <span className="text-muted">
            Last ({shortDate(exercise.last_on!)}): {describeSets(last, unit)}
          </span>
          <br />
          {hint(last, target, unit)}
        </p>
      )}
      {sets.length > 0 && (
        <ol className="divide-line divide-y">
          {sets.map((set, i) => (
            <SetLine key={set.id} {...props} set={set} number={i + 1} />
          ))}
        </ol>
      )}
      {add.data?.new_record && <p className="text-brand font-semibold">New record!</p>}
      <SetForm
        name={exercise.name}
        unit={unit}
        start={target ?? sets.at(-1) ?? null}
        button="Add set"
        error={add.error?.message}
        onSave={(set) => {
          add.mutate({ id: crypto.randomUUID(), exercise_id: exercise.id, ...set });
          props.onSet();
        }}
      />
      <FormVideo
        name={exercise.name}
        youtubeId={exercise.youtube_id}
        cues={exercise.cues}
      />
      {swapping && (
        <ExercisePicker
          muscle={exercise.muscle}
          not={props.planned}
          onPick={(next) => {
            setSwapping(false);
            props.onSwap(next);
          }}
          onClose={() => setSwapping(false)}
        />
      )}
    </li>
  );
}

function SetLine(props: Props & { set: Planned["sets"][number]; number: number }) {
  const { set, number, unit, exercise } = props;
  const [editing, setEditing] = useState(false);
  const queryClient = useQueryClient();
  const params = { path: { set_id: set.id } };
  const change = useMutation({
    mutationFn: async (body: { weight: number; reps: number } | null) => {
      if (body) await api.PATCH("/sets/{set_id}", { params, body });
      else await api.DELETE("/sets/{set_id}", { params });
    },
    onSuccess: () => setEditing(false),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: gymKey(props.occurrenceId) }),
  });
  if (!editing) {
    return (
      <li className="flex min-h-11 items-center justify-between">
        <span className="tabular-nums">
          {number}. {describeSets([set], unit)}
        </span>
        {/^(temp|waiting)-/.test(set.id) ? (
          <span className="text-muted text-sm">
            {set.id.startsWith("temp-") ? "Saving…" : "Waiting for a connection"}
          </span>
        ) : (
          <button
            className="plain"
            aria-label={`Change set ${number} of ${exercise.name}`}
            onClick={() => setEditing(true)}
          >
            Change
          </button>
        )}
      </li>
    );
  }
  return (
    <li className="grid gap-2 py-3">
      <SetForm
        name={`Set ${number} of ${exercise.name}`}
        unit={unit}
        start={set}
        button="Save"
        error={change.error?.message}
        onSave={(body) => change.mutate(body)}
      />
      <div className="flex gap-2">
        <button className="quiet" onClick={() => change.mutate(null)}>
          Delete set
        </button>
        <button className="plain" onClick={() => setEditing(false)}>
          Cancel
        </button>
      </div>
    </li>
  );
}
