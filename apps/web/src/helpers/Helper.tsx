import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { api, type Occurrence } from "../api/client";
import { PlanHelper } from "./PlanHelper";

// Each helper is its own file to download, and only when a task needs it
const GymHelper = lazy(() =>
  import("../gym/GymHelper").then((m) => ({ default: m.GymHelper })),
);
const InternshipHelper = lazy(() =>
  import("../internships/InternshipHelper").then((m) => ({ default: m.InternshipHelper })),
);
const CookingHelper = lazy(() =>
  import("../cooking/CookingHelper").then((m) => ({ default: m.CookingHelper })),
);

/** The right help for this task. The server decides which one it is. */
export function Helper({ occurrence }: { occurrence: Occurrence }) {
  const occurrenceId = occurrence.id;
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
  const view = helper.data;
  return (
    <Suspense fallback={<Skeleton />}>
      {view.kind === "gym" && <GymHelper occurrenceId={occurrenceId} view={view} />}
      {view.kind === "internships" && (
        <InternshipHelper occurrenceId={occurrenceId} view={view} />
      )}
      {view.kind === "cooking" && (
        <CookingHelper occurrenceId={occurrenceId} view={view} />
      )}
      {view.kind === "general" && (
        <PlanHelper
          occurrenceId={occurrenceId}
          questId={occurrence.quest_id}
          method={occurrence.verification_method}
          view={view}
        />
      )}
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
