import { useState } from "react";
import { api } from "../api/client";
import { useCheckIn } from "./useCheckIn";

export function HonorCheckIn({ occurrenceId }: { occurrenceId: string }) {
  const [sentence, setSentence] = useState("");
  const checkIn = useCheckIn(() =>
    api.POST("/occurrences/{occurrence_id}/honor", {
      params: { path: { occurrence_id: occurrenceId } },
      body: { sentence },
    }),
  );
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        checkIn.mutate();
      }}
    >
      <label>
        What did you do?
        <input
          value={sentence}
          maxLength={500}
          onChange={(e) => setSentence(e.target.value)}
        />
      </label>
      {checkIn.isError && <p role="alert">{checkIn.error.message}</p>}
      <button disabled={checkIn.isPending}>Mark done</button>
    </form>
  );
}
