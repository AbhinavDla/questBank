import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { components } from "../api/schema";

type Application = components["schemas"]["ApplicationOut"];
const STATES: [Application["status"], string][] = [
  ["offer", "Offer"],
  ["interview", "Interview"],
  ["applied", "Applied"],
  ["rejected", "Rejected"],
];

export function ApplicationsPage() {
  const queryClient = useQueryClient();
  const applications = useQuery({
    queryKey: ["applications"],
    queryFn: async () => (await api.GET("/me/applications")).data!,
  });
  const change = useMutation({
    mutationFn: ({ id, status }: Pick<Application, "id" | "status">) =>
      api.PATCH("/applications/{application_id}", {
        params: { path: { application_id: id } },
        body: { status },
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  });
  if (applications.isError) return <p role="alert">{applications.error.message}</p>;
  if (!applications.data) return <p role="status">Loading…</p>;
  return (
    <section>
      <h1>Applications</h1>
      {applications.data.length === 0 && (
        <p>Nothing yet. Log one in an internships task, and it shows up here.</p>
      )}
      {change.isError && <p role="alert">{change.error.message}</p>}
      {STATES.map(([state, heading]) => {
        const group = applications.data.filter(({ status }) => status === state);
        if (group.length === 0) return null;
        return (
          <section key={state}>
            <h2>
              {heading} ({group.length})
            </h2>
            <ul className="grid gap-3">
              {group.map(({ id, company, role, url, status }) => (
                <li key={id} className="card grid grid-cols-[1fr_auto] items-center gap-3">
                  <a href={url} target="_blank" rel="noreferrer" className="min-w-0 truncate">
                    {company}, {role}
                  </a>
                  <select
                    aria-label={`State of ${company}, ${role}`}
                    value={status}
                    onChange={(event) =>
                      change.mutate({
                        id,
                        status: event.target.value as Application["status"],
                      })
                    }
                  >
                    {STATES.map(([value, name]) => (
                      <option key={value} value={value}>
                        {name}
                      </option>
                    ))}
                  </select>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </section>
  );
}
