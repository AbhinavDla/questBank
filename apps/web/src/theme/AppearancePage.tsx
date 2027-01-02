import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { ProgressRing } from "../today/ProgressRing";
import { THEMES } from "./useTheme";

type User = components["schemas"]["UserOut"];
type Changes = components["schemas"]["ProfilePatch"];

const MODES = [
  ["system", "Like my device"],
  ["light", "Light"],
  ["dark", "Dark"],
];
const DENSITIES = [
  ["comfortable", "Comfortable"],
  ["compact", "Compact"],
];

export function AppearancePage() {
  const me = useMe();
  if (!me.data) return <p role="status">Loading…</p>;
  return <Appearance user={me.data} />;
}

function Appearance({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const [trying, setTrying] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: async (body: Changes) => (await api.PATCH("/me", { body })).data!,
    // useAccountLook sees the new user, and repaints the page
    onSuccess: (updated) => queryClient.setQueryData(["me"], updated),
  });
  return (
    <section>
      <h1>Appearance</h1>
      <Choice
        legend="Light or dark"
        options={MODES}
        value={user.theme_mode}
        onChange={(theme_mode) => save.mutate({ theme_mode } as Changes)}
      />
      <Choice
        legend="Spacing"
        options={DENSITIES}
        value={user.density}
        onChange={(density) => save.mutate({ density } as Changes)}
      />
      {save.isError && <p role="alert">{save.error.message}</p>}
      <h2>Theme</h2>
      <ul className="grid grid-cols-2 gap-3">
        {THEMES.map(({ id, name }) => (
          <li key={id} data-theme={id}>
            <button
              className="border-line bg-page text-ink grid w-full gap-2 border py-3"
              aria-pressed={user.theme_preset === id}
              onClick={() => setTrying(id)}
            >
              <span className="flex justify-center gap-1" aria-hidden="true">
                <span className="bg-brand size-5 rounded-full" />
                <span className="bg-risk size-5 rounded-full" />
                <span className="bg-locked size-5 rounded-full" />
              </span>
              {name}
              {user.theme_preset === id && (
                <span className="text-muted text-sm font-normal">In use</span>
              )}
            </button>
          </li>
        ))}
      </ul>
      {trying && (
        <div className="mt-6 grid gap-3">
          <Preview theme={trying} />
          <button
            onClick={() => {
              save.mutate({ theme_preset: trying } as Changes);
              setTrying(null);
            }}
          >
            Apply
          </button>
          <button className="quiet" onClick={() => setTrying(null)}>
            Cancel
          </button>
        </div>
      )}
    </section>
  );
}

/** A small Today. Only this box has the theme, because CSS variables are inherited. */
function Preview({ theme }: { theme: string }) {
  const name = THEMES.find(({ id }) => id === theme)?.name;
  return (
    <figure
      data-theme={theme}
      aria-label={`Preview of ${name}`}
      className="border-line bg-page text-ink grid gap-3 rounded-xl border p-4"
    >
      <div className="flex items-center justify-between">
        <div>
          <p className="text-2xl font-semibold">Today</p>
          <p className="text-muted">1 of 2 done</p>
        </div>
        <ProgressRing percent={50} />
      </div>
      <div className="card flex items-center justify-between">
        <div>
          <p className="font-medium">Push day</p>
          <p className="text-muted text-sm">Gym, $5.00 earned</p>
        </div>
        <span className="text-brand text-sm font-semibold">Done</span>
      </div>
      <div className="card">
        <p className="font-medium">Read 20 pages</p>
        <p className="text-risk text-sm">Doing this today also makes up for Monday.</p>
      </div>
    </figure>
  );
}

function Choice(props: {
  legend: string;
  options: string[][];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <fieldset className="mb-4">
      <legend>{props.legend}</legend>
      {props.options.map(([value, label]) => (
        <label key={value}>
          <input
            type="radio"
            name={props.legend}
            checked={props.value === value}
            onChange={() => props.onChange(value)}
          />
          {label}
        </label>
      ))}
    </fieldset>
  );
}
