import { useState } from "react";
import { Link } from "react-router";
import { MUSCLES, useChooseWorkout, type GymView, type Muscle } from "./api";
import { ExerciseCard } from "./ExerciseCard";
import { ExercisePicker } from "./ExercisePicker";
import { RestTimer } from "./RestTimer";
import { Templates } from "./Templates";
import { useWaitingSets, withWaiting } from "./waitingSets";
import { shortDate } from "./weights";

type Props = { occurrenceId: string; view: GymView };

export function GymHelper({ occurrenceId, view: saved }: Props) {
  const view = withWaiting(saved, occurrenceId, useWaitingSets());
  const choose = useChooseWorkout(occurrenceId);
  const [restingSince, setRestingSince] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const ids = view.exercises.map((exercise) => exercise.id);
  const muscles = view.muscles as Muscle[];

  const toggle = (muscle: Muscle) => {
    const next = muscles.includes(muscle)
      ? muscles.filter((other) => other !== muscle)
      : [...muscles, muscle];
    if (next.length > 0) choose.mutate({ muscles: next });
  };
  const plan = (exercise_ids: string[]) => choose.mutate({ muscles, exercise_ids });

  return (
    <section>
      <fieldset disabled={choose.isPending} className="mb-4 gap-2">
        <legend className="mb-2">
          {view.source === "ask" ? "Pick what you're training today" : "Training today"}
        </legend>
        {MUSCLES.map((muscle) => (
          <button
            key={muscle}
            className={muscles.includes(muscle) ? "" : "quiet"}
            aria-pressed={muscles.includes(muscle)}
            onClick={() => toggle(muscle)}
          >
            {muscle[0].toUpperCase() + muscle.slice(1)}
          </button>
        ))}
      </fieldset>
      {view.forgiven.length > 0 && (
        <p className="mb-4">
          You trained {view.forgiven.join(" and ")} in the last 48 hours, so there's no
          makeup for that.
        </p>
      )}
      {view.repeats && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <span>Your last workout like this, from {shortDate(view.repeats)}</span>
          <button
            className="plain px-0"
            onClick={() => choose.mutate({ muscles, fresh: true })}
          >
            Suggest different exercises
          </button>
        </div>
      )}
      {choose.isError && <p role="alert">{choose.error.message}</p>}
      {restingSince && (
        <RestTimer
          key={restingSince}
          startedAt={restingSince}
          onStop={() => setRestingSince(null)}
        />
      )}
      <ul className="grid gap-3">
        {view.exercises.map((exercise) => (
          <ExerciseCard
            key={exercise.id}
            occurrenceId={occurrenceId}
            exercise={exercise}
            unit={view.unit}
            planned={ids}
            onSet={() => setRestingSince(Date.now())}
            onSwap={(next) => plan(ids.map((id) => (id === exercise.id ? next.id : id)))}
          />
        ))}
      </ul>
      {muscles.length > 0 && (
        <button className="quiet mt-3 w-full" onClick={() => setAdding(!adding)}>
          Add an exercise
        </button>
      )}
      {adding && (
        <ExercisePicker
          not={ids}
          onPick={(next) => {
            setAdding(false);
            plan([...ids, next.id]);
          }}
          onClose={() => setAdding(false)}
        />
      )}
      <Templates
        occurrenceId={occurrenceId}
        view={view}
        onUse={({ muscles, exercise_ids }) =>
          choose.mutate({ muscles: muscles as Muscle[], exercise_ids })
        }
      />
      <p className="mt-3">
        <Link to="/workouts">Your workouts and records</Link>
      </p>
    </section>
  );
}
