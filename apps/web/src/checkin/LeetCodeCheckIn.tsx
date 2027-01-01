import { Link } from "react-router";
import { api } from "../api/client";
import { useCheckIn } from "./useCheckIn";

export function LeetCodeCheckIn({ occurrenceId }: { occurrenceId: string }) {
  const verify = useCheckIn(() =>
    api.POST("/occurrences/{occurrence_id}/leetcode", {
      params: { path: { occurrence_id: occurrenceId } },
    }),
  );
  return (
    <div className="grid gap-3">
      <p>
        We count the different problems you solved today. We also look by ourselves every
        15 minutes. Your username is in your <Link to="/profile">profile</Link>.
      </p>
      {verify.isError && <p role="alert">{verify.error.message}</p>}
      <button onClick={() => verify.mutate()} disabled={verify.isPending}>
        Check my LeetCode
      </button>
    </div>
  );
}
