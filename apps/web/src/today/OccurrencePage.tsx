import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";
import { api, type Occurrence } from "../api/client";
import { CheckIn } from "../checkin/CheckIn";
import { Helper } from "../helpers/Helper";
import { METHODS, TASK_TYPES } from "../quests/labels";
import { Attempts } from "./Attempts";
import { MakeupLine } from "./MakeupLine";

export function OccurrencePage() {
  const { id = "" } = useParams();
  const occurrence = useQuery({
    queryKey: ["occurrence", id],
    queryFn: async () =>
      (await api.GET("/occurrences/{occurrence_id}", {
        params: { path: { occurrence_id: id } },
      })).data!,
  });

  if (occurrence.isPending) return <p role="status">Loading…</p>;
  if (occurrence.isError) return <p role="alert">{occurrence.error.message}</p>;
  const { title, task_type, verification_method, local_date } = occurrence.data;
  return (
    <section>
      <h1 className="mb-1">{title}</h1>
      <p className="text-muted mb-4">
        {TASK_TYPES[task_type]}, {local_date}. Proof: {METHODS[verification_method]}
      </p>
      <MakeupLine occurrence={occurrence.data} />
      <Helper occurrence={occurrence.data} />
      <h2 id="check-in">Check in</h2>
      <CheckIn occurrence={occurrence.data} />
      <Attempts occurrenceId={id} />
      <h2>Note</h2>
      <Note occurrence={occurrence.data} />
    </section>
  );
}

function Note({ occurrence }: { occurrence: Occurrence }) {
  const queryClient = useQueryClient();
  const [note, setNote] = useState(occurrence.focus_note ?? "");
  const save = useMutation({
    mutationFn: () =>
      api.PATCH("/occurrences/{occurrence_id}", {
        params: { path: { occurrence_id: occurrence.id } },
        body: { focus_note: note.trim() || null },
      }),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["occurrence", occurrence.id] }),
        queryClient.invalidateQueries({ queryKey: ["today"] }),
        queryClient.invalidateQueries({ queryKey: ["helper", occurrence.id] }),
      ]),
  });
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <label>
        Focus for today
        <input
          value={note}
          maxLength={120}
          placeholder="Chest and back"
          onChange={(e) => setNote(e.target.value)}
        />
      </label>
      {save.isError && <p role="alert">{save.error.message}</p>}
      {save.isSuccess && <p role="status">Saved</p>}
      <button className="quiet" disabled={save.isPending}>Save note</button>
    </form>
  );
}
