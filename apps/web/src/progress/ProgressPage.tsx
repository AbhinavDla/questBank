import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api/client";
import { useMe } from "../auth/useMe";
import { formatCents } from "../pledge/money";
import { useLedger } from "../pledge/useLedger";
import { MoneySplit } from "./MoneySplit";
import { WeekGrid } from "./WeekGrid";

const percent = (value: number | null) => (value === null ? "Not yet" : `${value}%`);
const days = (count: number) => `${count} ${count === 1 ? "day" : "days"}`;

export function ProgressPage() {
  const money = useMe().data?.money_stake_enabled ?? true;
  const ledger = useLedger();
  const stats = useQuery({
    queryKey: ["stats"],
    queryFn: async () => (await api.GET("/me/stats")).data!,
  });
  const week = useQuery({
    queryKey: ["stats", "week"],
    queryFn: async () => (await api.GET("/calendar")).data!,
  });

  if (stats.isError) return <p role="alert">{stats.error.message}</p>;
  if (!stats.data) return <p role="status">Loading…</p>;
  const { month } = stats.data;
  return (
    <section>
      <h1>Progress</h1>
      <dl className="card grid grid-cols-2 gap-4">
        <Number name="Streak" value={days(month.current_streak)} />
        <Number name="Best streak" value={days(month.best_streak)} />
        <Number name="This week" value={percent(stats.data.week_percent)} />
        <Number name="Last 30 days" value={percent(month.percent)} />
      </dl>
      <p className="text-muted mt-2 text-sm">
        A day counts when nothing was missed, or when you made it up the next day.
      </p>
      {money && ledger.data && (
        <>
          <h2>Your money</h2>
          <MoneySplit ledger={ledger.data} />
          <p className="text-muted mt-2 text-sm">
            Since you started: {formatCents(stats.data.earned_back)} earned back,{" "}
            {formatCents(stats.data.forfeited)} forfeited.
          </p>
        </>
      )}
      <h2>This week</h2>
      {week.data && <WeekGrid tasks={week.data} />}
      <h2>With friends</h2>
      <p>
        <Link to="/groups">Groups and leaderboards</Link>
      </p>
    </section>
  );
}

function Number({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}
