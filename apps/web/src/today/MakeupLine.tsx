import type { Occurrence } from "../api/client";

/** Says what a makeup on this card means for the user. */
export function MakeupLine({ occurrence }: { occurrence: Occurrence }) {
  const { makeup, target_count: target } = occurrence;
  if (!makeup) return null;
  const day = new Date(`${makeup.missed_on}T12:00`).toLocaleDateString(undefined, {
    weekday: "long",
  });
  if (makeup.status === "done") {
    return <p className="text-brand text-sm">{day}'s share is back.</p>;
  }
  if (makeup.status !== "pending") return null;
  if (makeup.own_card) {
    return <p className="text-risk text-sm">Makeup from {day}. Today is the last day.</p>;
  }
  const counts = ["timer", "application_log", "leetcode"].includes(
    occurrence.verification_method,
  );
  return (
    <p className="text-risk text-sm">
      {counts
        ? `${target ?? "Your target"} more today makes up for ${day}.`
        : `Doing this today also makes up for ${day}.`}
    </p>
  );
}
