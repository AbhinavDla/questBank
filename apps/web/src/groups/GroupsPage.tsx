import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { api } from "../api/client";

export function GroupsPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const groups = useQuery({
    queryKey: ["groups"],
    queryFn: async () => (await api.GET("/groups")).data!,
  });
  const create = useMutation({
    mutationFn: async () => (await api.POST("/groups", { body: { name } })).data!,
    onSuccess: (group) => {
      void queryClient.invalidateQueries({ queryKey: ["groups"] });
      navigate(`/groups/${group.id}`);
    },
  });
  if (groups.isError) return <p role="alert">{groups.error.message}</p>;
  if (!groups.data) return <p role="status">Loading…</p>;
  return (
    <section>
      <h1>Groups</h1>
      {groups.data.length === 0 && (
        <p>Friends keep each other honest. Start a group, and send them the link.</p>
      )}
      <ul className="grid gap-3">
        {groups.data.map(({ id, name }) => (
          <li key={id}>
            <Link to={`/groups/${id}`} className="card block font-semibold no-underline">
              {name}
            </Link>
          </li>
        ))}
      </ul>
      <h2>New group</h2>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          create.mutate();
        }}
      >
        <label>
          Name
          <input
            required
            maxLength={40}
            value={name}
            placeholder="Study Squad"
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        {create.isError && <p role="alert">{create.error.message}</p>}
        <button disabled={create.isPending}>Create</button>
      </form>
    </section>
  );
}
