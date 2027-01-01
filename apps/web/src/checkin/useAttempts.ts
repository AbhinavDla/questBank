import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getAttempts, type Verification } from "./photoApi";
import { refreshTask } from "./useCheckIn";

export const isOpen = (attempt: Verification) =>
  attempt.status === "checking" || attempt.status === "pending_review";

/** Every try for one task. Asks again while the worker is still checking one. */
export function useAttempts(occurrenceId: string) {
  const queryClient = useQueryClient();
  const queryKey = ["attempts", occurrenceId];
  return useQuery({
    queryKey,
    queryFn: async () => {
      const before = queryClient.getQueryData<Verification[]>(queryKey);
      const attempts = await getAttempts(occurrenceId);
      const justAnswered = before?.some(isOpen) && !attempts.some(isOpen);
      if (justAnswered) void refreshTask(queryClient);
      return attempts;
    },
    refetchInterval: (query) => {
      const open = query.state.data?.find(isOpen);
      if (!open) return false;
      return open.status === "checking" ? 2_000 : 30_000;
    },
  });
}
