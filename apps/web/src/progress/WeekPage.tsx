import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { useMe } from "../auth/useMe";
import { useToday } from "../today/useToday";
import { LOOKS } from "./WeekGrid";

/** Seven days side by side on a laptop, and one below the other on a phone. */
export function WeekPage() {
  const today = useToday().data?.local_date;
  const [weeks, setWeeks] = useState(0); // from this one
  const week = useQuery({
    queryKey: ["stats", "week", today, weeks],
    queryFn: async () => {
      const week_of = addDays(today!, weeks * 7);
      const params = { query: { week_of } };
      return (await api.GET("/calendar", { params })).data!;
    },
    enabled: today !== undefined,
    placeholderData: keepPreviousData, // no blank page between two weeks
  });
  const firstDay = useMe().data?.week_start;

  if (week.isError) return <p role="alert">{week.error.message}</p>;
  if (!week.data || !today || !firstDay) return <p role="status">Loading…</p>;
  const first = startOfWeek(addDays(today, weeks * 7), firstDay);
  const days = Array.from({ length: 7 }, (_, n) => addDays(first, n));
  return (
    <section className="lg:relative lg:left-1/2 lg:w-[60rem] lg:-translate-x-1/2">
      <h1>Week</h1>
      <div className="mb-4 flex justify-between gap-3">
        <button className="quiet" onClick={() => setWeeks(weeks - 1)}>
          Earlier
        </button>
        {/* Days are planned two weeks ahead, so there's nothing beyond next week */}
        <button className="quiet" disabled={weeks >= 1} onClick={() => setWeeks(weeks + 1)}>
          Later
        </button>
      </div>
      <ol className="grid gap-3 lg:grid-cols-7">
        {days.map((day) => (
          <li key={day} className={`card p-3 ${day === today ? "border-brand" : ""}`}>
            <h2 className="mt-0 mb-2 text-sm">
              {new Date(`${day}T12:00`).toLocaleDateString(undefined, {
                weekday: "short",
                month: "short",
                day: "numeric",
              })}
              {day === today && <span className="text-brand"> Today</span>}
            </h2>
            <ul className="grid gap-2 text-sm">
              {week.data
                .filter((task) => task.day === day)
                .map((task) => {
                  const [word, look] = LOOKS[task.status] ?? [task.status, ""];
                  return (
                    <li key={task.quest_id}>
                      <span className="block truncate">{task.title}</span>
                      <span className={look}>{word}</span>
                    </li>
                  );
                })}
            </ul>
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Dates as text, counted in UTC, so no clock change can move a day. */
export function addDays(day: string, count: number): string {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

/** firstDay: 1 is Monday and 7 is Sunday, like the API. */
export function startOfWeek(day: string, firstDay: number): string {
  const weekday = new Date(`${day}T00:00:00Z`).getUTCDay() || 7;
  return addDays(day, -((weekday - firstDay + 7) % 7));
}
