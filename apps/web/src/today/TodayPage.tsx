import { useState } from "react";
import { Link } from "react-router";
import type { Occurrence } from "../api/client";
import { HonorCheckIn } from "../checkin/HonorCheckIn";
import { formatCents } from "../pledge/money";
import { finishedPledge, PledgeResult } from "../pledge/PledgeResult";
import { usePledges } from "../pledge/useLedger";
import { STRENGTH, TASK_TYPES } from "../quests/labels";
import { MakeupLine } from "./MakeupLine";
import { PracticeWeek } from "./PracticeWeek";
import { ProgressRing } from "./ProgressRing";
import { ScreenTime } from "./ScreenTime";
import { Sorting } from "./Sorting";
import { useToday } from "./useToday";

export function TodayPage() {
  const today = useToday();
  const finished = finishedPledge(usePledges().data);
  const [sorting, setSorting] = useState(false);

  if (today.isPending) return <TodaySkeleton />;
  if (today.isError) {
    return (
      <p role="alert">
        {today.error.message}{" "}
        <button onClick={() => today.refetch()}>Retry</button>
      </p>
    );
  }
  const { occurrences, progress } = today.data;
  const worth = (cards: Occurrence[]) =>
    cards.reduce((sum, card) => sum + (card.share_cents ?? 0), 0);
  const atStake = worth(occurrences.filter((o) => !isOff(o)));
  const earned = worth(occurrences.filter((o) => o.status === "completed"));
  if (occurrences.length === 0) {
    return (
      <section>
        <PracticeWeek />
      {finished && <PledgeResult pledge={finished} />}
        <h1>Nothing due today</h1>
        <p className="flex flex-wrap gap-x-6">
          <Link to="/quests/new">Create a quest</Link>
          <Link to="/week">This week</Link>
        </p>
      </section>
    );
  }
  return (
    <section>
      <PracticeWeek />
      {finished && <PledgeResult pledge={finished} />}
      <ScreenTime />
      <header className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="mb-1">Today</h1>
          <p className="text-muted">
            {progress.done} of {progress.total} done
          </p>
          {atStake > 0 && (
            <p className="text-muted">
              {formatCents(earned)} earned today of {formatCents(atStake)} at stake
            </p>
          )}
        </div>
        <ProgressRing percent={progress.percent} />
      </header>
      {sorting ? (
        <Sorting occurrences={occurrences} onDone={() => setSorting(false)} />
      ) : (
        <>
          <ul className="grid gap-3">
            {occurrences.map((o) => (
              <QuestCard key={o.id} occurrence={o} />
            ))}
          </ul>
          <p className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <Link to="/week">This week</Link>
            {occurrences.length > 1 && (
              <button className="plain px-0" onClick={() => setSorting(true)}>
                Change the order
              </button>
            )}
          </p>
        </>
      )}
    </section>
  );
}

const isOff = (o: Occurrence) => ["frozen", "excused"].includes(o.status);

function QuestCard({ occurrence }: { occurrence: Occurrence }) {
  const done = occurrence.status === "completed";
  const off = isOff(occurrence);
  return (
    <li className="card grid gap-3">
      <div className="flex items-center justify-between gap-4">
        <div>
          <Link to={`/occurrences/${occurrence.id}`} className="font-medium">
            {occurrence.title}
          </Link>
          <p className="text-muted text-sm">
            {TASK_TYPES[occurrence.task_type]}
            {occurrence.focus_note && `: ${occurrence.focus_note}`}
            {occurrence.share_cents != null &&
              `, ${formatCents(occurrence.share_cents)} ${done ? "earned" : "at stake"}`}
          </p>
          <MakeupLine occurrence={occurrence} />
        </div>
        {done && (
          <p className="text-right text-sm">
            <span className="text-brand font-semibold">Done</span>
            {occurrence.completed_at && (
              <span className="text-muted block">
                {new Date(occurrence.completed_at).toLocaleTimeString(undefined, {
                  timeStyle: "short",
                })}
                , {STRENGTH[occurrence.completed_via ?? "honor"]}
              </span>
            )}
          </p>
        )}
        {off && <span className="text-muted text-sm">Day off</span>}
      </div>
      {!done && !off && occurrence.verification_method === "honor" && (
        <HonorCheckIn occurrenceId={occurrence.id} />
      )}
    </li>
  );
}

function TodaySkeleton() {
  return (
    <div role="status" aria-label="Loading today" className="grid animate-pulse gap-3">
      <div className="bg-line h-8 w-32 rounded" />
      <div className="card h-20" />
      <div className="card h-20" />
    </div>
  );
}
