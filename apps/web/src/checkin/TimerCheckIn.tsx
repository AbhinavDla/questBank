import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api/client";
import { CameraCapture } from "../camera/CameraCapture";
import { useScreenOn } from "../camera/useScreenOn";
import { sendTimerPhoto } from "./photoApi";
import { useCheckIn } from "./useCheckIn";
import { useNow } from "./useNow";

const EVERY = 15_000;

export function TimerCheckIn({ occurrenceId }: { occurrenceId: string }) {
  const [problem, setProblem] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  if (running) {
    return (
      <Running
        occurrenceId={occurrenceId}
        onEnd={(message) => {
          setProblem(message);
          setRunning(false);
        }}
      />
    );
  }
  return (
    <div className="grid gap-3">
      {problem && <p role="alert">{problem}</p>}
      <p>
        Keep the app open. It asks for two photos on the way, and you have 60 seconds for
        each. Away for more than 2 minutes, and the timer waits for you.
      </p>
      <button onClick={() => setRunning(true)}>Start the timer</button>
    </div>
  );
}

type RunningProps = { occurrenceId: string; onEnd: (message: string) => void };

function Running({ occurrenceId, onEnd }: RunningProps) {
  const params = { path: { occurrence_id: occurrenceId } };
  useScreenOn();
  const now = useNow();
  // The first call starts the timer, and every later one says "I'm still here".
  const timer = useQuery({
    queryKey: ["timer", occurrenceId],
    queryFn: async () =>
      (await api.POST("/occurrences/{occurrence_id}/timer", { params })).data!,
    refetchInterval: EVERY,
    refetchIntervalInBackground: true,
    gcTime: 0, // never begin with the numbers of an earlier run
    retry: false, // the next beat is the retry
  });
  const photo = useMutation({
    mutationFn: (taken: Blob) => sendTimerPhoto(occurrenceId, taken),
    onSettled: () => timer.refetch(),
  });
  const finish = useCheckIn(() =>
    api.POST("/occurrences/{occurrence_id}/timer/finish", { params }),
  );

  // No connection for a moment is fine. An answer from the server that says no isn't.
  const refused = timer.error instanceof ApiError ? timer.error.message : null;
  useEffect(() => {
    if (refused && !finish.isSuccess) onEnd(refused);
  }, [refused, finish.isSuccess, onEnd]);

  const asking = timer.data?.photo_in_seconds != null;
  useEffect(() => {
    if (asking) navigator.vibrate?.([300, 200, 300]);
  }, [asking]);

  if (!timer.data) return <p role="status">Starting…</p>;
  const { counted_seconds, minutes, minutes_with_makeup, photo_in_seconds } = timer.data;
  // Between two beats we count on, but never further than the server will
  const since = Math.min(120, Math.max(0, Math.floor((now - timer.dataUpdatedAt) / 1000)));
  const counted = counted_seconds + since;
  const left = Math.max(0, minutes * 60 - counted);
  const more = Math.max(0, minutes_with_makeup * 60 - counted);
  return (
    <div className="grid gap-3">
      <p role="timer" className="text-center text-5xl font-semibold tabular-nums">
        {clock(left)}
      </p>
      {photo_in_seconds != null && (
        <div className="card grid gap-3">
          <p role="alert" className="font-semibold">
            Show what you're doing. {Math.max(0, photo_in_seconds - since)} seconds left
          </p>
          {photo.isError && <p role="alert">{photo.error.message}</p>}
          <CameraCapture onPhoto={(taken) => photo.mutate(taken)} busy={photo.isPending} />
        </div>
      )}
      {minutes_with_makeup > minutes && left === 0 && (
        <p>
          Today is covered.{" "}
          {more > 0
            ? `Keep going for ${clock(more)} to make up for yesterday too.`
            : "Yesterday is covered too."}
        </p>
      )}
      {finish.isError && <p role="alert">{finish.error.message}</p>}
      <button
        onClick={() => finish.mutate()}
        disabled={left > 0 || photo_in_seconds != null || finish.isPending}
      >
        Finish
      </button>
    </div>
  );
}

export function clock(seconds: number): string {
  const rest = String(seconds % 60).padStart(2, "0");
  return `${Math.floor(seconds / 60)}:${rest}`;
}
