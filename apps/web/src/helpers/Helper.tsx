import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { api } from "../api/client";

// Each helper is its own file to download, and only when a task needs it
const GymHelper = lazy(() =>
  import("../gym/GymHelper").then((m) => ({ default: m.GymHelper })),
);

/** The right help for this task. The server decides which one it is. */
export function Helper({ occurrenceId }: { occurrenceId: string }) {
  const helper = useQuery({
    queryKey: ["helper", occurrenceId],
    queryFn: async () =>
      (
        await api.GET("/occurrences/{occurrence_id}/helper", {
          params: { path: { occurrence_id: occurrenceId } },
        })
      ).data!,
  });
  if (helper.isError && !helper.data) {
    return (
      <div className="grid justify-items-start gap-2">
        <p role="alert">{helper.error.message}</p>
        <button className="quiet" onClick={() => helper.refetch()}>
          Try again
        </button>
      </div>
    );
  }
  if (!helper.data) return <Skeleton />;
  return (
    <Suspense fallback={<Skeleton />}>
      {helper.data.kind === "gym" && (
        <GymHelper occurrenceId={occurrenceId} view={helper.data} />
      )}
      {helper.data.kind === "general" && <Tips tips={helper.data.tips} />}
    </Suspense>
  );
}

/** As tall as the real thing, so nothing jumps when it arrives. */
function Skeleton() {
  return (
    <div role="status" className="grid gap-3">
      <span className="sr-only">Loading your helper…</span>
      {[1, 2, 3].map((n) => (
        <div key={n} className="card bg-line/40 h-36 motion-safe:animate-pulse" />
      ))}
    </div>
  );
}

function Tips({ tips }: { tips: string[] }) {
  return (
    <ul className="list-disc pl-5">
      {tips.map((tip) => (
        <li key={tip}>{tip}</li>
      ))}
    </ul>
  );
}
