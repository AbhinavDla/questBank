import type { Occurrence } from "../api/client";
import { METHODS } from "../quests/labels";
import { HonorCheckIn } from "./HonorCheckIn";
import { LeetCodeCheckIn } from "./LeetCodeCheckIn";
import { PhotoCheckIn } from "./PhotoCheckIn";
import { TimerCheckIn } from "./TimerCheckIn";

/** The right way to prove this task. */
export function CheckIn({ occurrence }: { occurrence: Occurrence }) {
  if (occurrence.status === "completed") {
    return (
      <p className="text-brand font-semibold">
        Done. Proof: {METHODS[occurrence.completed_via ?? "honor"]}
      </p>
    );
  }
  if (["frozen", "excused"].includes(occurrence.status)) {
    return <p className="text-muted">A day off. This doesn't count, either way.</p>;
  }
  switch (occurrence.verification_method) {
    case "honor":
      return <HonorCheckIn occurrenceId={occurrence.id} />;
    case "timer":
      return <TimerCheckIn occurrenceId={occurrence.id} />;
    case "leetcode":
      return <LeetCodeCheckIn occurrenceId={occurrence.id} />;
    case "photo":
      return (
        <PhotoCheckIn questId={occurrence.quest_id} occurrenceId={occurrence.id} />
      );
    case "meal_photo":
      return (
        <PhotoCheckIn meal questId={occurrence.quest_id} occurrenceId={occurrence.id} />
      );
    default: // application_log
      return <p>This completes itself when your log above reaches the target.</p>;
  }
}
