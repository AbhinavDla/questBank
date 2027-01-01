import { api } from "../api/client";
import { useAttempts } from "../checkin/useAttempts";
import { useCheckIn } from "../checkin/useCheckIn";

const WORDS: Record<string, string> = {
  checking: "Checking",
  accepted: "Accepted",
  rejected: "Not accepted",
  pending_review: "Waiting",
};

/** Every try and its reason, so nobody has to guess why it didn't count. */
export function Attempts({ occurrenceId }: { occurrenceId: string }) {
  const attempts = useAttempts(occurrenceId);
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
            {attempt.can_appeal && <Appeal id={attempt.id} />}
          </li>
        ))}
      </ul>
    </>
  );
}

function Appeal({ id }: { id: string }) {
  const appeal = useCheckIn(() =>
    api.POST("/verifications/{verification_id}/appeal", {
      params: { path: { verification_id: id } },
    }),
  );
  return (
    <div className="grid justify-items-start gap-1">
      <button className="quiet" onClick={() => appeal.mutate()} disabled={appeal.isPending}>
        Appeal: I really did it
      </button>
      <p className="text-muted text-sm">Three a month, for when the check is wrong.</p>
      {appeal.isError && <p role="alert">{appeal.error.message}</p>}
    </div>
  );
}
