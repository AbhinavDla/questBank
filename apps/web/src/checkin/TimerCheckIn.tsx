import { useMutation } from "@tanstack/react-query";
import { api } from "../api/client";
import { useCheckIn } from "./useCheckIn";
import { useNow } from "./useNow";

export function TimerCheckIn({ occurrenceId }: { occurrenceId: string }) {
  const params = { path: { occurrence_id: occurrenceId } };
  const now = useNow();
  const start = useMutation({
    mutationFn: async () =>
      (await api.POST("/occurrences/{occurrence_id}/timer", { params })).data!,
  });
  const finish = useCheckIn(() =>
    api.POST("/occurrences/{occurrence_id}/timer/finish", { params }),
  );

  if (!start.data) {
    return (
      <div className="grid gap-3">
        {start.isError && <p role="alert">{start.error.message}</p>}
        <button onClick={() => start.mutate()} disabled={start.isPending}>
          Start the timer
        </button>
      </div>
    );
  }
  const { started_at, minutes, minutes_with_makeup } = start.data;
  const passed = Math.floor((now - Date.parse(started_at)) / 1000);
  const left = Math.max(0, minutes * 60 - passed);
  const more = Math.max(0, minutes_with_makeup * 60 - passed);
  return (
    <div className="grid gap-3">
      <p role="timer" className="text-center text-5xl font-semibold tabular-nums">
        {clock(left)}
      </p>
      {minutes_with_makeup > minutes && left === 0 && (
        <p>
          Today is covered.{" "}
          {more > 0
            ? `Keep going for ${clock(more)} to make up for yesterday too.`
            : "Yesterday is covered too."}
        </p>
      )}
      {finish.isError && <p role="alert">{finish.error.message}</p>}
      <button onClick={() => finish.mutate()} disabled={left > 0 || finish.isPending}>
        Finish
      </button>
    </div>
  );
}

export function clock(seconds: number): string {
  const rest = String(seconds % 60).padStart(2, "0");
  return `${Math.floor(seconds / 60)}:${rest}`;
}
