import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Occurrence } from "../api/client";

/** Buttons and not dragging: they also work with a keyboard and a screen reader. */
export function Sorting(props: { occurrences: Occurrence[]; onDone: () => void }) {
  const queryClient = useQueryClient();
  // A quest can have two cards, one of them for yesterday. They move together.
  const [quests, setQuests] = useState(() => [
    ...new Map(props.occurrences.map((o) => [o.quest_id, o.title])),
  ]);
  const save = useMutation({
    mutationFn: () =>
      api.PUT("/quests/order", { body: { quest_ids: quests.map(([id]) => id) } }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["today"] });
      props.onDone();
    },
  });
  const swap = (at: number) => {
    const next = [...quests];
    [next[at], next[at + 1]] = [next[at + 1], next[at]];
    setQuests(next);
  };
  return (
    <div className="grid gap-3">
      <ol className="grid gap-3">
        {quests.map(([id, title], at) => (
          <li key={id} className="card flex items-center gap-2">
            <span className="min-w-0 flex-1 truncate font-medium">{title}</span>
            <button
              className="quiet"
              aria-label={`Move ${title} up`}
              disabled={at === 0}
              onClick={() => swap(at - 1)}
            >
              Up
            </button>
            <button
              className="quiet"
              aria-label={`Move ${title} down`}
              disabled={at === quests.length - 1}
              onClick={() => swap(at)}
            >
              Down
            </button>
          </li>
        ))}
      </ol>
      {save.isError && <p role="alert">{save.error.message}</p>}
      <button onClick={() => save.mutate()} disabled={save.isPending}>
        Save this order
      </button>
    </div>
  );
}
