import { useLocation } from "react-router";
import { useMe } from "../auth/useMe";
import { PracticeWeek } from "../today/PracticeWeek";
import { DepositForm } from "./DepositForm";
import { History } from "./History";
import { formatCents } from "./money";
import { PledgeForm } from "./PledgeForm";
import { finishedPledge, PledgeResult } from "./PledgeResult";
import { Unlock } from "./Unlock";
import { useLedger, usePledges, type Ledger, type Pledge } from "./useLedger";

const SHOWN = [
  ["wallet", "Wallet"],
  ["locked", "Locked"],
  ["at_risk", "On hold"],
  ["earned_back", "Earned back"],
  ["forfeited", "Forfeited"],
] as const;

export function MoneyPage() {
  // "Start a new pledge with the same quests" brings them along
  const same = (useLocation().state as { quests?: string[] } | null)?.quests;
  const me = useMe();
  const ledger = useLedger();
  const pledges = usePledges();

  if (ledger.isError) return <p role="alert">{ledger.error.message}</p>;
  if (!ledger.data || !pledges.data || !me.data) return <p role="status">Loading…</p>;
  const money = me.data.money_stake_enabled;
  const rollover = ledger.data.rollover_pending;
  const active = pledges.data.find((p) => ["active", "closing"].includes(p.status));
  const finished = finishedPledge(pledges.data);
  return (
    <section>
      <h1>{money ? "Money" : "Your stake"}</h1>
      {money && <Balances ledger={ledger.data} />}
      {money && rollover > 0 && (
        <p className="mt-4">{formatCents(rollover)} is waiting for your next pledge.</p>
      )}
      {finished && (
        <div className="mt-6">
          <PledgeResult pledge={finished} />
        </div>
      )}
      <h2>{active ? "Your pledge" : "New pledge"}</h2>
      <PracticeWeek />
      {active ? (
        <ActivePledge pledge={active} />
      ) : (
        <PledgeForm
          key={same?.join()}
          money={money}
          screen={me.data.screen_time_stake_enabled}
          only={same}
        />
      )}
      {money && (
        <>
          <h2>Set money aside</h2>
          <DepositForm />
          <h2>History</h2>
          <History />
        </>
      )}
    </section>
  );
}

function Balances({ ledger }: { ledger: Ledger }) {
  return (
    <dl className="card grid grid-cols-2 gap-4">
      {SHOWN.map(([account, label]) => (
        <div key={account}>
          <dt id={account}>{label}</dt>
          <dd aria-labelledby={account}>{formatCents(ledger[account])}</dd>
        </div>
      ))}
    </dl>
  );
}

function ActivePledge({ pledge }: { pledge: Pledge }) {
  const money = pledge.money_cents > 0;
  return (
    <div className="card grid gap-3">
      <p>
        {money && `${formatCents(pledge.money_cents + pledge.rollover_cents)} `}
        {money && pledge.screen_time_enabled && "and "}
        {pledge.screen_time_enabled && "your screen time "}
        from {pledge.starts_on} to {pledge.ends_on}
      </p>
      <progress
        max={100}
        value={pledge.percent_of_period}
        aria-label="How much of the period has passed"
      />
      <p className="text-muted text-sm">
        {pledge.percent_of_period}% of the period has passed.
        {money && ` ${formatCents(pledge.locked)} is still locked.`}
      </p>
      <Unlock pledge={pledge} />
    </div>
  );
}
