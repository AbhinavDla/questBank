import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useDebounced } from "../quests/useDebounced";
import { formatCents, parseDollars } from "./money";
// The most that one page can hold. Nobody has 100 habits.
const ALL = { params: { query: { limit: 100 } } };

type Terms = components["schemas"]["PledgeIn"];

type Props = { money?: boolean; screen?: boolean; only?: string[] };

/** What the person chose in their profile: a stake of money, of screen time, or both. */
export function PledgeForm({ money = true, screen = false, only }: Props) {
  const queryClient = useQueryClient();
  const [amount, setAmount] = useState("");
  const [startsOn, setStartsOn] = useState("");
  const [endsOn, setEndsOn] = useState("");
  const [touched, setLeft] = useState<string[]>(); // quests the user left out
  const [weights, setWeights] = useState<Record<string, number>>({});
  // One key per pledge, not per tap. A retry of the same form reuses it.
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [screenTime, setScreenTime] = useState(screen || !money);
  const [honorOk, setHonorOk] = useState(false);
  const cents = money && amount !== "" ? parseDollars(amount) : 0;

  const quests = useQuery({
    queryKey: ["quests"],
    queryFn: async () => (await api.GET("/quests", ALL)).data!.items,
  });
  const others = quests.data?.filter((q) => only && !only.includes(q.id)) ?? [];
  const left = touched ?? others.map((q) => q.id);
  const chosen = quests.data?.filter((q) => !left.includes(q.id)) ?? [];
  const onHonor = chosen.filter((q) => q.verification_method === "honor");
  const ready =
    cents !== null && (cents > 0 || screenTime) && startsOn && endsOn && chosen.length > 0;
  const terms: Terms | null = ready
    ? {
        money_cents: cents,
        screen_time_enabled: screenTime,
        starts_on: startsOn,
        ends_on: endsOn,
        quest_ids: chosen.map((q) => q.id),
        weights: Object.fromEntries(
          chosen.filter((q) => (weights[q.id] ?? 1) > 1).map((q) => [q.id, weights[q.id]]),
        ),
        honor_ok: honorOk,
      }
    : null;

  const lock = useMutation({
    mutationFn: (body: Terms) =>
      api.POST("/pledges", { params: { header: { "Idempotency-Key": key } }, body }),
    onSuccess: async () => {
      setKey(crypto.randomUUID()); // the next pledge is a new one
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["ledger"] }),
        queryClient.invalidateQueries({ queryKey: ["today"] }),
      ]);
    },
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (terms) lock.mutate(terms);
      }}
    >
      {money && (
        <label>
          Amount in dollars
          <input
            inputMode="decimal"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </label>
      )}
      {amount !== "" && cents === null && (
        <p role="alert">Enter an amount like 60 or 60.50</p>
      )}
      <label>
        <input
          type="checkbox"
          checked={screenTime}
          onChange={(e) => setScreenTime(e.target.checked)}
        />
        Put my screen time at stake
      </label>
      {screenTime && (
        <p className="text-muted text-sm">
          After a day under 100%, you get 30 or 60 minutes of social, video and games. You
          set the limit on your phone yourself. Calls, messages, maps, school, health and
          banking are never limited.
        </p>
      )}
      <div className="grid grid-cols-2 gap-4">
        <label>
          First day
          <input
            type="date"
            value={startsOn}
            onChange={(e) => setStartsOn(e.target.value)}
          />
        </label>
        <label>
          Last day
          <input
            type="date"
            value={endsOn}
            onChange={(e) => setEndsOn(e.target.value)}
          />
        </label>
      </div>
      <fieldset className="grid">
        <legend>What does it cover?</legend>
        {quests.data?.map((quest) => (
          <div key={quest.id} className="flex items-center justify-between gap-3">
            <label>
              <input
                type="checkbox"
                checked={!left.includes(quest.id)}
                onChange={(e) =>
                  setLeft(
                    e.target.checked
                      ? left.filter((id) => id !== quest.id)
                      : [...left, quest.id],
                  )
                }
              />
              {quest.title}
            </label>
            <select
              aria-label={`Weight of ${quest.title}`}
              className="w-32"
              value={weights[quest.id] ?? 1}
              onChange={(e) =>
                setWeights({ ...weights, [quest.id]: Number(e.target.value) })
              }
            >
              {[1, 2, 3, 4, 5].map((n) => (
                <option key={n} value={n}>
                  {n === 1 ? "Normal" : `${n} times`}
                </option>
              ))}
            </select>
          </div>
        ))}
      </fieldset>
      {onHonor.length > 0 && (
        <label>
          <input
            type="checkbox"
            checked={honorOk}
            onChange={(e) => setHonorOk(e.target.checked)}
          />
          I understand {onHonor.length === 1 ? "this quest is" : "these quests are"} on
          the honor system: {onHonor.map((q) => q.title).join(", ")}
        </label>
      )}
      {terms && <Preview terms={terms} />}
      <p className="text-muted text-sm">
        Once it's locked, the amount, the dates and the days can't change.
      </p>
      {lock.isError && <p role="alert">{lock.error.message}</p>}
      {lock.isSuccess && <p role="status">Locked. Good luck!</p>}
      <button disabled={!terms || (onHonor.length > 0 && !honorOk) || lock.isPending}>Lock it</button>
    </form>
  );
}

function Preview({ terms }: { terms: Terms }) {
  const asked = useDebounced(JSON.stringify(terms));
  const preview = useQuery({
    queryKey: ["preview", asked],
    queryFn: async () =>
      (await api.POST("/pledges/preview", { body: JSON.parse(asked) as Terms })).data!,
    retry: false,
  });
  if (preview.isError) return <p role="alert">{preview.error.message}</p>;
  if (!preview.data) return <p role="status">Working out the shares…</p>;
  const { shares, total_cents, rollover_cents } = preview.data;
  return (
    <details className="card">
      <summary className="min-h-11 content-center">
        {shares.length} tasks{total_cents > 0 && `, ${formatCents(total_cents)} in total`}
        {rollover_cents > 0 &&
          `, with ${formatCents(rollover_cents)} rolled over from your last pledge`}
      </summary>
      <ul className="text-sm tabular-nums">
        {shares.map((share, n) => (
          <li key={n} className="flex justify-between py-1">
            <span>
              {share.day}, {share.title}
            </span>
            {share.share_cents > 0 && <span>{formatCents(share.share_cents)}</span>}
          </li>
        ))}
      </ul>
    </details>
  );
}
