import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { useMe } from "../auth/useMe";
import { Coach } from "./Coach";
import { ProgressChart } from "./ProgressChart";
import { describeSets, shortDate } from "./weights";

/** What you've lifted: your records, and every workout. */
export function WorkoutsPage() {
  const unit = useMe().data?.units ?? "kg";
  const records = useQuery({
    queryKey: ["records"],
    queryFn: async () => (await api.GET("/me/records")).data!,
  });
  const workouts = useQuery({
    queryKey: ["workouts"],
    queryFn: async () => (await api.GET("/me/workouts")).data!,
  });
  const [open, setOpen] = useState<string>();

  if (records.isError) return <p role="alert">{records.error.message}</p>;
  if (!records.data) return <p role="status">Loading…</p>;
  if (records.data.length === 0) {
    return (
      <>
        <h1>Workouts</h1>
        <p>Nothing yet. Log a set in a gym task, and it shows up here.</p>
      </>
    );
  }
  return (
    <section>
      <h1>Workouts</h1>
      <Coach />
      <h2>Best sets</h2>
      <ul className="card divide-line divide-y py-1">
        {records.data.map(({ exercise_id, name, weight, reps, done_on }) => (
          <li key={exercise_id}>
            <button
              className="text-ink flex min-h-12 w-full items-center justify-between gap-3 bg-transparent px-0 text-left"
              aria-expanded={open === exercise_id}
              onClick={() => setOpen(open === exercise_id ? undefined : exercise_id)}
            >
              <span>{name}</span>
              <span className="text-muted text-sm tabular-nums">
                {describeSets([{ weight, reps }], unit)}, {shortDate(done_on)}
              </span>
            </button>
            {open === exercise_id && <History exerciseId={exercise_id} unit={unit} />}
          </li>
        ))}
      </ul>
      <h2>Every workout</h2>
      <ul className="grid gap-3">
        {workouts.data?.map((workout) => (
          <li key={workout.occurrence_id} className="card">
            <p className="font-semibold">
              {shortDate(workout.done_on)}, {workout.muscles.join(" and ")}
            </p>
            <p className="text-muted text-sm">
              {workout.total_sets} {workout.total_sets === 1 ? "set" : "sets"}:{" "}
              {workout.exercises.join(", ")}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function History({ exerciseId, unit }: { exerciseId: string; unit: string }) {
  const history = useQuery({
    queryKey: ["records", exerciseId],
    queryFn: async () =>
      (
        await api.GET("/exercises/{exercise_id}/history", {
          params: { path: { exercise_id: exerciseId } },
        })
      ).data!,
  });
  if (!history.data) return <p role="status">Loading…</p>;
  return (
    <div className="grid gap-3 pb-4">
      {history.data.length >= 3 && (
        <>
          <ProgressChart points={history.data} unit={unit} />
          <p className="text-muted text-sm">
            The line shows an estimated one-rep max: weight × (1 + reps ÷ 30).
          </p>
        </>
      )}
      <ul className="text-sm">
        {history.data.toReversed().map(({ day, sets }) => (
          <li key={day}>
            {shortDate(day)}: {describeSets(sets, unit)}
          </li>
        ))}
      </ul>
    </div>
  );
}
