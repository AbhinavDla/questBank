import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

/** The limit that each of the last 30 days began with. */
export function ScreenTimePage() {
  const days = useQuery({
    queryKey: ["screen-time-days"],
    queryFn: async () => (await api.GET("/me/screen-time-days")).data!,
  });
  if (days.isError) return <p role="alert">{days.error.message}</p>;
  if (!days.data) return <p role="status">Loading…</p>;
  const free = days.data.filter((day) => day.limit_minutes === null).length;
  return (
    <section>
      <h1>Screen time</h1>
      {days.data.length === 0 ? (
        <p>Nothing yet. A day shows up here once screen time is part of your pledge.</p>
      ) : (
        <>
          <p className="mb-4">
            {free} of the last {days.data.length} days with a pledge had no limit.
          </p>
          <ol className="grid grid-cols-[repeat(auto-fill,minmax(5.5rem,1fr))] gap-2">
            {days.data.map(({ day, limit_minutes }) => (
              <li
                key={day}
                className={`card p-2 text-center text-sm ${limit_minutes === null ? "border-brand" : ""}`}
              >
                <span className="text-muted block">
                  {new Date(`${day}T12:00`).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                  })}
                </span>
                <span className={limit_minutes === null ? "text-brand font-semibold" : ""}>
                  {limit_minutes === null ? "No limit" : `${limit_minutes} min`}
                </span>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
