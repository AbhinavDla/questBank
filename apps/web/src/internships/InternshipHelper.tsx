import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { refreshTask } from "../checkin/useCheckIn";

type View = components["schemas"]["InternshipsView"];
const ROLES = ["software", "data", "design"];

export function InternshipHelper({ occurrenceId, view }: { occurrenceId: string; view: View }) {
  const queryClient = useQueryClient();
  const key = ["helper", occurrenceId];
  const remove = useMutation({
    mutationFn: (id: string) =>
      api.DELETE("/applications/{application_id}", {
        params: { path: { application_id: id } },
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  });
  return (
    <section className="grid gap-4">
      <div className="card grid gap-2">
        <p className="text-lg font-semibold tabular-nums">
          {view.count} / {view.target} today
        </p>
        <progress value={view.count} max={view.target} aria-label="Applications today" />
        {view.done && <p className="text-brand font-semibold">Done. Well applied.</p>}
      </div>
      <LogForm
        occurrenceId={occurrenceId}
        onLogged={(next) => {
          queryClient.setQueryData(key, next);
          void queryClient.invalidateQueries({ queryKey: ["applications"] });
          if (next.done) void refreshTask(queryClient);
        }}
      />
      {view.applications.length > 0 && (
        <ul className="card divide-line divide-y py-1">
          {view.applications.map(({ id, company, role }) => (
            <li key={id} className="flex min-h-12 items-center justify-between gap-3">
              <span className="min-w-0 truncate">
                {company}, {role}
              </span>
              <button
                className="plain px-0"
                aria-label={`Delete ${company}, ${role}`}
                onClick={() => remove.mutate(id)}
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
      <Link to="/applications">All your applications</Link>
      <Sources sources={view.sources} />
    </section>
  );
}

function LogForm(props: { occurrenceId: string; onLogged: (view: View) => void }) {
  const empty = { company: "", role: "", url: "" };
  const [entry, setEntry] = useState(empty);
  const log = useMutation({
    mutationFn: async () =>
      (
        await api.POST("/occurrences/{occurrence_id}/applications", {
          params: { path: { occurrence_id: props.occurrenceId } },
          body: { ...entry, resume_tailored: false, referral_asked: false },
        })
      ).data!,
    onSuccess: (view) => {
      setEntry(empty);
      props.onLogged(view);
    },
  });
  const field = (name: keyof typeof entry) => ({
    required: true,
    value: entry[name],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) =>
      setEntry({ ...entry, [name]: event.target.value }),
  });
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        log.mutate();
      }}
    >
      <label>
        Link to the posting
        <input type="url" maxLength={2000} placeholder="https://" {...field("url")} />
      </label>
      <label>
        Company
        <input maxLength={100} {...field("company")} />
      </label>
      <label>
        Role
        <input maxLength={100} {...field("role")} />
      </label>
      {log.isError && <p role="alert">{log.error.message}</p>}
      <button disabled={log.isPending}>I applied</button>
    </form>
  );
}

function Sources({ sources }: { sources: View["sources"] }) {
  const [role, setRole] = useState("");
  const shown = sources.filter(({ roles }) => !role || !roles.length || roles.includes(role));
  return (
    <div>
      <h2 className="mt-0">Where to look</h2>
      <label className="mb-3">
        Kind of role
        <select value={role} onChange={(event) => setRole(event.target.value)}>
          <option value="">All</option>
          {ROLES.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <ul className="grid gap-3">
        {shown.map(({ name, about, url }) => (
          <li key={name} className="card flex items-center justify-between gap-3">
            <div>
              <p className="font-semibold">{name}</p>
              <p className="text-muted text-sm">{about}</p>
            </div>
            <a
              href={url}
              target="_blank"
              rel="noreferrer"
              aria-label={`Open ${name} in a new tab`}
              className="grid min-h-11 place-items-center"
            >
              Open
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}
