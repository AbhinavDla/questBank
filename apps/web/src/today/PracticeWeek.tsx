import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api/client";
import { useMe } from "../auth/useMe";
import { usePledges } from "../pledge/useLedger";
import { useToday } from "./useToday";

const DAY = 24 * 60 * 60 * 1000;

/** The first seven days have no stakes. Afterwards: how it went, and what's next. */
export function PracticeWeek() {
  const queryClient = useQueryClient();
  const today = useToday().data?.local_date;
  const endsOn = useMe().data?.practice_week_ends_on;
  const end = useMutation({
    mutationFn: async () => (await api.POST("/me/practice-week/end")).data!,
    onSuccess: (me) => queryClient.setQueryData(["me"], me),
  });
  if (!endsOn || !today) return null;
  // Two dates without a time: both are midnight UTC, so the difference is exact
  const left = Math.round((Date.parse(endsOn) - Date.parse(today)) / DAY);
  if (left < 0) return left > -14 ? <PracticeResult /> : null;
  return (
    <div className="card mb-6 grid gap-2">
      <p className="font-semibold">Practice week, day {7 - left} of 7</p>
      <p className="text-muted text-sm">Nothing is at stake yet. Try everything.</p>
      {end.isError && <p role="alert">{end.error.message}</p>}
      <button className="quiet" onClick={() => end.mutate()} disabled={end.isPending}>
        End practice week
      </button>
    </div>
  );
}

function PracticeResult() {
  const pledges = usePledges();
  const stats = useQuery({
    queryKey: ["stats"],
    queryFn: async () => (await api.GET("/me/stats")).data!,
  });
  if (pledges.data?.length !== 0 || !stats.data) return null;
  return (
    <div className="card mb-6 grid gap-2">
      <p className="font-semibold">Your practice week is over</p>
      <p>
        {stats.data.month.percent === null
          ? "You can put something at stake now."
          : `You finished ${stats.data.month.percent}% of your tasks. With a pledge, that share of the money would be back with you.`}
      </p>
      <Link to="/money">Start my first pledge</Link>
    </div>
  );
}
