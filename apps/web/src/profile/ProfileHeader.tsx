import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { Link } from "react-router";
import { api, API_URL } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../pledge/money";
import { shortDate } from "../gym/weights";

type User = components["schemas"]["UserOut"];

/** Who you are and how it's going, above the settings. */
export function ProfileHeader({ user }: { user: User }) {
  const stats = useQuery({
    queryKey: ["stats"],
    queryFn: async () => (await api.GET("/me/stats")).data!,
  }).data;
  const overview = useQuery({
    queryKey: ["overview"],
    queryFn: async () => (await api.GET("/me/overview")).data!,
  }).data;
  const since = new Date(user.created_at).toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
  });
  const numbers: [string, React.ReactNode][] = [];
  if (stats) {
    const { percent, current_streak, best_streak } = stats.month;
    numbers.push(["Last 30 days", percent === null ? "Not yet" : `${percent}%`]);
    numbers.push(["Streak, and best", `${current_streak}, ${best_streak}`]);
    if (user.money_stake_enabled) {
      numbers.push(["Earned back", formatCents(stats.earned_back)]);
      numbers.push(["Forfeited", formatCents(stats.forfeited)]);
    }
  }
  if (overview) {
    numbers.push(["Freeze days left", overview.freezes_left]);
    numbers.push(["Appeals left", overview.appeals_left]);
    if (overview.unlimited_days !== null) {
      const link = <Link to="/screen-time">{overview.unlimited_days}</Link>;
      numbers.push(["Unlimited days this month", link]);
    }
  }
  return (
    <section className="mb-8">
      <h1>Profile</h1>
      <div className="mb-4 flex items-center gap-4">
        <Avatar user={user} />
        <div>
          <p className="text-lg font-semibold">{user.display_name}</p>
          <p className="text-muted text-sm">Member since {since}</p>
        </div>
      </div>
      {numbers.length > 0 && (
        <dl className="card grid grid-cols-2 gap-4">
          {numbers.map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {overview && overview.unlocks.length > 0 && (
        <details className="mt-3">
          <summary className="min-h-11 content-center">
            Emergency unlocks ({overview.unlocks.length})
          </summary>
          <ul>
            {overview.unlocks.map(({ starts_on, ends_on, completed_at }) => (
              <li key={completed_at}>
                {shortDate(completed_at.slice(0, 10))}: the pledge from{" "}
                {shortDate(starts_on)} to {shortDate(ends_on)}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

function Avatar({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const change = useMutation({
    mutationFn: async (photo: File | null) => {
      if (!photo) return (await api.DELETE("/me/avatar")).data!;
      const form = new FormData();
      form.set("photo", photo);
      return (await api.PUT("/me/avatar", { body: form as unknown as { photo: string } }))
        .data!;
    },
    onSuccess: (updated) => queryClient.setQueryData(["me"], updated),
  });
  return (
    <div className="grid justify-items-center">
      {user.avatar_url ? (
        <img
          src={API_URL + user.avatar_url}
          alt="Your photo"
          className="size-20 rounded-full object-cover"
        />
      ) : (
        <span
          aria-hidden
          className="bg-brand text-onbrand grid size-20 place-items-center rounded-full text-2xl font-semibold"
        >
          {initials(user.display_name)}
        </span>
      )}
      <input
        ref={input}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        aria-label="New photo of you"
        className="sr-only"
        tabIndex={-1}
        onChange={(event) => {
          const photo = event.target.files?.[0];
          event.target.value = ""; // so the same file can be picked again
          if (photo) change.mutate(photo);
        }}
      />
      <button
        className="plain text-sm"
        disabled={change.isPending}
        onClick={() => input.current?.click()}
      >
        {change.isPending ? "Saving…" : "Change photo"}
      </button>
      {user.avatar_url && (
        <button className="plain text-sm" onClick={() => change.mutate(null)}>
          Remove
        </button>
      )}
      {change.isError && <p role="alert">{change.error.message}</p>}
    </div>
  );
}

/** "Ana María Ruiz" is AR, and "Sam" is S. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/);
  const picked = words.length > 1 ? [words[0], words.at(-1)!] : words;
  return picked.map((word) => [...word][0]?.toUpperCase() ?? "").join("");
}
