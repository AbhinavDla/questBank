import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { components } from "../api/schema";

type Application = components["schemas"]["ApplicationOut"];
type Changes = Partial<components["schemas"]["ApplicationPatch"]>;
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
    mutationFn: ({ id, ...body }: { id: string } & Changes) =>
      api.PATCH("/applications/{application_id}", {
        params: { path: { application_id: id } },
        body: body as components["schemas"]["ApplicationPatch"],
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["applications"] }),
  });
  if (applications.isError) return <p role="alert">{applications.error.message}</p>;
  if (!applications.data) return <p role="status">Loading…</p>;
  // A change shows at once, before the server has answered
  const { id: changed, ...latest } = (change.isPending && change.variables) || { id: "" };
  const shown = applications.data.map((a) => (a.id === changed ? { ...a, ...latest } : a));
  return (
    <section>
      <h1>Applications</h1>
      {applications.data.length === 0 && (
        <p>Nothing yet. Log one in an internships task, and it shows up here.</p>
      )}
      {change.isError && <p role="alert">{change.error.message}</p>}
      {STATES.map(([state, heading]) => {
        const group = shown.filter(({ status }) => status === state);
        if (group.length === 0) return null;
        return (
          <section key={state}>
            <h2>
              {heading} ({group.length})
            </h2>
            <ul className="grid gap-3">
              {group.map(({ id, company, role, url, status, ...list }) => (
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
                  <div className="col-span-2 flex flex-wrap items-center gap-x-5 text-sm">
                    <label>
                      <input
                        type="checkbox"
                        checked={list.resume_tailored}
                        onChange={(e) =>
                          change.mutate({ id, resume_tailored: e.target.checked })
                        }
                      />
                      Resume tailored
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={list.referral_asked}
                        onChange={(e) =>
                          change.mutate({ id, referral_asked: e.target.checked })
                        }
                      />
                      Referral asked
                    </label>
                    <label>
                      Follow up on
                      <input
                        type="date"
                        aria-label={`Follow up with ${company} on`}
                        value={list.follow_up_on ?? ""}
                        onChange={(e) =>
                          change.mutate({ id, follow_up_on: e.target.value || null })
                        }
                      />
                    </label>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </section>
  );
}
