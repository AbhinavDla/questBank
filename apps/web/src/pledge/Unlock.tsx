import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { refreshTask } from "../checkin/useCheckIn";
import type { Pledge } from "./useLedger";

const SENTENCE = "I am choosing to give up on my goal";

/** Possible, but never by accident: a reason, a sentence, a wait, and a second yes. */
export function Unlock({ pledge }: { pledge: Pledge }) {
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const [sentence, setSentence] = useState("");
  const params = { path: { pledge_id: pledge.id } };
  const onSuccess = () => refreshTask(queryClient);
  const ask = useMutation({
    mutationFn: () =>
      api.POST("/pledges/{pledge_id}/unlock-requests", {
        params,
        body: { reason, sentence },
      }),
    onSuccess,
  });
  const cancel = useMutation({
    mutationFn: () =>
      api.DELETE("/pledges/{pledge_id}/unlock-requests/current", { params }),
    onSuccess,
  });
  const confirm = useMutation({
    mutationFn: () =>
      api.POST("/pledges/{pledge_id}/unlock-requests/current/confirm", { params }),
    onSuccess,
  });
  const error = ask.error ?? cancel.error ?? confirm.error;

  if (pledge.unlock) {
    const from = new Date(pledge.unlock.cooldown_ends_at);
    return (
      <div className="grid gap-3">
        <p>
          You asked to unlock this pledge. You can confirm from{" "}
          {from.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}.
          Until then, everything goes on as usual.
        </p>
        {error && <p role="alert">{error.message}</p>}
        <button onClick={() => cancel.mutate()} disabled={cancel.isPending}>
          Keep my pledge
        </button>
        <button
          className="quiet"
          onClick={() => confirm.mutate()}
          disabled={confirm.isPending}
        >
          Unlock it now
        </button>
      </div>
    );
  }
  return (
    <details>
      <summary className="text-muted min-h-11 content-center text-sm">
        Emergency unlock
      </summary>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          ask.mutate();
        }}
      >
        <p>
          This ends the pledge early. You wait at least 24 hours, and then 10% of what is
          still locked goes to your next pledge. The rest goes back to your wallet.
        </p>
        <label>
          Why?
          <input
            value={reason}
            maxLength={200}
            onChange={(e) => setReason(e.target.value)}
          />
        </label>
        <label>
          Type: {SENTENCE}
          <input value={sentence} onChange={(e) => setSentence(e.target.value)} />
        </label>
        {error && <p role="alert">{error.message}</p>}
        <button
          className="quiet"
          disabled={reason.trim().length < 3 || sentence !== SENTENCE || ask.isPending}
        >
          Start the waiting time
        </button>
      </form>
    </details>
  );
}
