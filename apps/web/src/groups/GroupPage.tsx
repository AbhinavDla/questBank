import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { describeSets, shortDate } from "../gym/weights";

type Schemas = components["schemas"];
type Group = Schemas["GroupDetailOut"];
type Sharing = Schemas["Sharing"];

export function GroupPage() {
  const { id = "" } = useParams();
  const params = { path: { group_id: id } };
  const group = useQuery({
    queryKey: ["group", id],
    queryFn: async () => (await api.GET("/groups/{group_id}", { params })).data!,
  });
  if (group.isError) return <p role="alert">{group.error.message}</p>;
  if (!group.data) return <p role="status">Loading…</p>;
  return (
    <section>
      <h1>{group.data.name}</h1>
      <Board id={id} />
      <Feed id={id} />
      <Lifts id={id} />
      <SharingForm key={JSON.stringify(group.data.me)} group={group.data} />
      <Members group={group.data} />
    </section>
  );
}

function Board({ id }: { id: string }) {
  const me = useMe().data?.id;
  const board = useQuery({
    queryKey: ["group", id, "board"],
    queryFn: async () =>
      (
        await api.GET("/groups/{group_id}/leaderboard", {
          params: { path: { group_id: id } },
        })
      ).data!,
  });
  return (
    <>
      <h2 className="mt-0">This week</h2>
      {board.data?.length === 0 && (
        <p>Nobody is on the board yet. Turn on your percentage below to start it.</p>
      )}
      <ol className="grid gap-2">
        {board.data?.map(({ user_id, place, display_name, percent, done, due, streak }) => (
          <li
            key={user_id}
            className={`card grid grid-cols-[2rem_1fr_auto] items-center gap-3 ${
              user_id === me ? "border-brand" : ""
            }`}
          >
            <span className="text-lg font-semibold tabular-nums">{place}</span>
            <span className="min-w-0 truncate">{display_name}</span>
            <span className="text-right tabular-nums">
              <span className="font-semibold">{percent}%</span>
              <span className="text-muted block text-sm">
                {done} of {due}, {streak}-day streak
              </span>
            </span>
          </li>
        ))}
      </ol>
    </>
  );
}

function Feed({ id }: { id: string }) {
  const feed = useQuery({
    queryKey: ["group", id, "feed"],
    queryFn: async () =>
      (await api.GET("/groups/{group_id}/feed", { params: { path: { group_id: id } } }))
        .data!,
  });
  if (!feed.data?.length) return null;
  return (
    <>
      <h2>Lately</h2>
      <ul className="grid gap-2">
        {feed.data.map(({ display_name, local_date, done, due, unlocked_early, titles }) =>
          unlocked_early ? (
          <li key={local_date + display_name + "unlock"}>
            {display_name} unlocked a pledge early on {shortDate(local_date)}
          </li>
          ) : (
          <li key={local_date + display_name}>
            {display_name} did {done} of {due} on {shortDate(local_date)}
            {titles?.length ? `: ${titles.join(", ")}` : ""}
          </li>
        ))}
      </ul>
    </>
  );
}

function Lifts({ id }: { id: string }) {
  const lifts = useQuery({
    queryKey: ["group", id, "lifts"],
    queryFn: async () =>
      (await api.GET("/groups/{group_id}/lifts", { params: { path: { group_id: id } } }))
        .data!,
  });
  if (!lifts.data?.lifts.length) return null;
  const { unit, private: hidden } = lifts.data;
  const exercises = [...new Set(lifts.data.lifts.map((lift) => lift.exercise))];
  return (
    <>
      <h2>Best lifts</h2>
      {exercises.map((exercise) => (
        <div key={exercise} className="mb-4">
          <h3 className="font-semibold">{exercise}</h3>
          <ol className="list-decimal pl-6">
            {lifts.data.lifts
              .filter((lift) => lift.exercise === exercise)
              .map((lift) => (
                <li key={lift.display_name}>
                  {lift.display_name}, {describeSets([lift], unit)}
                </li>
              ))}
          </ol>
        </div>
      ))}
      {hidden.length > 0 && (
        <p className="text-muted text-sm">Private: {hidden.join(", ")}</p>
      )}
    </>
  );
}

const SWITCHES: [keyof Sharing, string][] = [
  ["share_completion", "My percentage and my streak"],
  ["share_titles", "The names of tasks I finished"],
  ["share_lifts", "My best lifts"],
];

function SharingForm({ group }: { group: Group }) {
  const [form, setForm] = useState(group.me);
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: () =>
      api.PUT("/groups/{group_id}/me", {
        params: { path: { group_id: group.id } },
        body: form,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["group", group.id] }),
  });
  return (
    <>
      <h2>What this group sees of me</h2>
      <form
        className="gap-1"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        {SWITCHES.map(([name, label]) => (
          <label key={name}>
            <input
              type="checkbox"
              checked={form[name]}
              onChange={(event) => setForm({ ...form, [name]: event.target.checked })}
            />
            {label}
          </label>
        ))}
        <p className="text-muted mb-2 text-sm">
          Never money, photos or places. Each group has its own switches.
        </p>
        {save.isError && <p role="alert">{save.error.message}</p>}
        <button disabled={save.isPending}>Save</button>
      </form>
    </>
  );
}

function Members({ group }: { group: Group }) {
  const me = useMe().data?.id;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const params = { path: { group_id: group.id } };
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["group", group.id] });
  const [leaving, setLeaving] = useState(false);

  const remove = useMutation({
    mutationFn: (member_id: string) =>
      api.DELETE("/groups/{group_id}/members/{member_id}", {
        params: { path: { ...params.path, member_id } },
      }),
    onSuccess: (_, member) => {
      if (member !== me) return refresh();
      void queryClient.invalidateQueries({ queryKey: ["groups"] });
      navigate("/groups", { replace: true });
    },
  });
  const reset = useMutation({
    mutationFn: () => api.POST("/groups/{group_id}/invite", { params }),
    onSuccess: refresh,
  });
  const error = remove.error ?? reset.error;
  return (
    <>
      <h2>Members</h2>
      <ul className="card divide-line divide-y py-1">
        {group.members.map(({ user_id, display_name, is_owner }) => (
          <li key={user_id} className="flex min-h-12 items-center justify-between">
            <span>
              {display_name}
              {is_owner && <span className="text-muted text-sm"> (owner)</span>}
            </span>
            {group.is_mine && user_id !== me && (
              <button
                className="plain px-0"
                aria-label={`Remove ${display_name}`}
                onClick={() => remove.mutate(user_id)}
              >
                Remove
              </button>
            )}
          </li>
        ))}
      </ul>
      <label className="mt-4">
        Invite link
        <input
          readOnly
          value={`${location.origin}/join/${group.invite_code}`}
          onFocus={(event) => event.target.select()}
        />
      </label>
      {error && <p role="alert">{error.message}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {group.is_mine && (
          <button className="quiet" onClick={() => reset.mutate()}>
            Make a new link
          </button>
        )}
        {leaving ? (
          <button onClick={() => me && remove.mutate(me)}>Yes, leave the group</button>
        ) : (
          <button className="quiet" onClick={() => setLeaving(true)}>
            Leave the group
          </button>
        )}
      </div>
    </>
  );
}
