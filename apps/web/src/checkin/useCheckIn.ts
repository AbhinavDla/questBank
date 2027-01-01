import { useMutation, useQueryClient } from "@tanstack/react-query";

/** Runs a check-in, then refreshes everything that a check-in changes. */
export function useCheckIn<T, Proof = void>(send: (proof: Proof) => Promise<T>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    // Forget one of these and that screen goes stale.
    onSuccess: () =>
      Promise.all(
        ["today", "occurrence", "ledger", "stats"].map((key) =>
          queryClient.invalidateQueries({ queryKey: [key] }),
        ),
      ),
  });
}
