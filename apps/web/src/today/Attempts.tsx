import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

const WORDS: Record<string, string> = {
  accepted: "Accepted",
  rejected: "Not accepted",
  pending_review: "Waiting",
};

/** Every try and its reason, so nobody has to guess why it didn't count. */
export function Attempts({ occurrenceId }: { occurrenceId: string }) {
  const attempts = useQuery({
    queryKey: ["occurrence", occurrenceId, "attempts"],
    queryFn: async () =>
      (await api.GET("/occurrences/{occurrence_id}/verifications", {
        params: { path: { occurrence_id: occurrenceId } },
      })).data!,
  });
  if (!attempts.data?.length) return null;
  return (
    <>
      <h2>Your tries</h2>
      <ul className="card divide-line grid divide-y">
        {attempts.data.map((attempt) => (
          <li key={attempt.id} className="py-2">
            {WORDS[attempt.status] ?? attempt.status},{" "}
            {new Date(attempt.created_at).toLocaleTimeString(undefined, {
              timeStyle: "short",
            })}
            {attempt.reasons.length > 0 && (
              <p className="text-muted text-sm">{attempt.reasons.join(". ")}</p>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
