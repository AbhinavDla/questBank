import { Link } from "react-router";
import type { Occurrence } from "../api/client";
import { HonorCheckIn } from "../checkin/HonorCheckIn";
import { formatCents } from "../pledge/money";
import { TASK_TYPES } from "../quests/labels";
import { MakeupLine } from "./MakeupLine";
import { PracticeWeek } from "./PracticeWeek";
import { ProgressRing } from "./ProgressRing";
import { ScreenTime } from "./ScreenTime";
import { useToday } from "./useToday";

export function TodayPage() {
  const today = useToday();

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
  if (occurrences.length === 0) {
    return (
      <section>
        <PracticeWeek />
        <h1>Nothing due today</h1>
        <Link to="/quests/new">Create a quest</Link>
      </section>
    );
  }
  return (
    <section>
      <PracticeWeek />
      <ScreenTime />
      <header className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="mb-1">Today</h1>
          <p className="text-muted">
            {progress.done} of {progress.total} done
          </p>
        </div>
        <ProgressRing percent={progress.percent} />
      </header>
      <ul className="grid gap-3">
        {occurrences.map((o) => (
          <QuestCard key={o.id} occurrence={o} />
        ))}
      </ul>
    </section>
  );
}

function QuestCard({ occurrence }: { occurrence: Occurrence }) {
  const done = occurrence.status === "completed";
  const off = ["frozen", "excused"].includes(occurrence.status);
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
        {done && <span className="text-brand text-sm font-semibold">Done</span>}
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
