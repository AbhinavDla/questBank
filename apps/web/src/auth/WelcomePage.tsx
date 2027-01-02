import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { QuestForm } from "../quests/QuestForm";
import { TimeZoneSelect } from "../profile/TimeZoneSelect";
import { useMe } from "./useMe";

type User = components["schemas"]["UserOut"];
type Changes = components["schemas"]["ProfilePatch"];

const STAKES = [
  { label: "Money", money: true, screen: false },
  { label: "Screen time", money: false, screen: true },
  { label: "Both", money: true, screen: true },
  { label: "Nothing for now", money: false, screen: false },
];

/** Three short steps after signing up. Every one of them can be skipped. */
export function WelcomePage() {
  const me = useMe();
  if (!me.data) return <p role="status">Loading…</p>;
  return <Steps user={me.data} />;
}

function Steps({ user }: { user: User }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [step, setStep] = useState(1);
  const [timezone, setTimezone] = useState(user.timezone);
  const [units, setUnits] = useState(user.units);
  const [stake, setStake] = useState(STAKES[3]);
  const save = useMutation({
    mutationFn: async (body: Changes) => (await api.PATCH("/me", { body })).data!,
    onSuccess: (updated) => {
      queryClient.setQueryData(["me"], updated);
      setStep((current) => current + 1);
    },
  });
  return (
    <section>
      <p className="text-muted text-sm">Step {step} of 3</p>
      {step === 1 && (
        <Step
          title={`Welcome, ${user.display_name}`}
          save={() => save.mutate({ timezone, units: units as Changes["units"] })}
        >
          <p>Your day ends at midnight where you live, so we need to know where that is.</p>
          <TimeZoneSelect value={timezone} onChange={setTimezone} />
          <label>
            Weights in
            <select value={units} onChange={(e) => setUnits(e.target.value)}>
              <option>kg</option>
              <option>lb</option>
            </select>
          </label>
        </Step>
      )}
      {step === 2 && (
        <Step
          title="What do you want to put at stake?"
          save={() =>
            save.mutate({
              money_stake_enabled: stake.money,
              screen_time_stake_enabled: stake.screen,
            })
          }
        >
          <p>
            You earn it back by doing what you planned. Your first 7 days are a practice
            week, and nothing is at stake in it. You can change this later.
          </p>
          <fieldset className="grid">
            <legend className="sr-only">What to put at stake</legend>
            {STAKES.map((choice) => (
              <label key={choice.label}>
                <input
                  type="radio"
                  name="stake"
                  checked={stake === choice}
                  onChange={() => setStake(choice)}
                />
                {choice.label}
              </label>
            ))}
          </fieldset>
        </Step>
      )}
      {step === 3 && (
        <>
          <h1>Your first quest</h1>
          <p className="mb-4">Something small that you can do today.</p>
          <QuestForm onSaved={() => navigate("/today", { replace: true })} />
        </>
      )}
      {save.isError && <p role="alert">{save.error.message}</p>}
      <p className="mt-6">
        <Link to="/today" replace>
          Skip, I'll look around first
        </Link>
      </p>
    </section>
  );
}

function Step(props: { title: string; save: () => void; children: ReactNode }) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        props.save();
      }}
    >
      <h1 className="mb-0">{props.title}</h1>
      {props.children}
      <button>Next</button>
    </form>
  );
}
