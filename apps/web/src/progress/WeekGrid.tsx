import type { components } from "../api/schema";

type Task = components["schemas"]["CalendarOut"];

// A word for every state, so colour is never the only signal.
export const LOOKS: Record<string, [string, string]> = {
  completed: ["Done", "text-brand"],
  recovered: ["Made up", "text-brand"],
  missed: ["Missed", "text-bad"],
  pending: ["Open", "text-muted"],
  frozen: ["Frozen", "text-muted"],
  excused: ["Excused", "text-muted"],
};

/** One row per day. Seven columns don't fit on a phone with real titles. */
export function WeekGrid({ tasks }: { tasks: Task[] }) {
  const days = [...new Set(tasks.map((task) => task.day))];
  if (days.length === 0) return <p className="text-muted">Nothing planned.</p>;
  return (
    <ul className="card divide-line grid divide-y">
      {days.map((day) => (
        <li key={day} className="grid grid-cols-[4rem_1fr] gap-2 py-2">
          <span className="text-muted text-sm">{shortDay(day)}</span>
          <ul>
            {tasks
              .filter((task) => task.day === day)
              .map((task) => {
                const [word, look] = LOOKS[task.status] ?? [task.status, ""];
                return (
                  <li key={task.quest_id} className="flex justify-between gap-3">
                    <span className="min-w-0 truncate">{task.title}</span>
                    <span className={`text-sm ${look}`}>{word}</span>
                  </li>
                );
              })}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function shortDay(day: string) {
  const options = { weekday: "short", day: "numeric" } as const;
  return new Date(`${day}T12:00`).toLocaleDateString(undefined, options);
}
