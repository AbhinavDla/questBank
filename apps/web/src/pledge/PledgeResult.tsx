import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api/client";
import { formatCents } from "./money";
import type { Pledge } from "./useLedger";

/** How the last pledge went, and the way into the next one. */
export function PledgeResult({ pledge }: { pledge: Pledge }) {
  const result = useQuery({
    queryKey: ["ledger", "result", pledge.id],
    queryFn: async () =>
      (
        await api.GET("/pledges/{pledge_id}/result", {
          params: { path: { pledge_id: pledge.id } },
        })
      ).data!,
  }).data;
  if (!result) return null;
  const { percent, makeups_done, best_streak } = result;
  const numbers: [string, string | number][] = [
    ["Done", `${percent ?? 0}%`],
    ["Best streak", `${best_streak} ${best_streak === 1 ? "day" : "days"}`],
    ["Makeups done", makeups_done],
  ];
  if (pledge.money_cents > 0) {
    numbers.push(["Earned back", formatCents(pledge.earned_total)]);
  }
  return (
    <section className="card mb-6 grid gap-4">
      <h2 className="m-0">Your pledge is finished</h2>
      <dl className="grid grid-cols-2 gap-4">
        {numbers.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {pledge.forfeited_total > 0 && (
        <p>{formatCents(pledge.forfeited_total)} will roll into your next pledge.</p>
      )}
      <Link to="/money" state={{ quests: result.quest_ids }}>
        Start a new pledge with the same quests
      </Link>
    </section>
  );
}

/** Only while it's the last thing that happened: a new pledge replaces it. */
export function finishedPledge(pledges: Pledge[] | undefined): Pledge | null {
  const last = pledges?.[0]; // newest first
  return last?.status === "completed" ? last : null;
}
