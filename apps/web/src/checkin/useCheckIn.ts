import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";

/** Everything a finished task changes. Forget one and that screen goes stale. */
export function refreshTask(queryClient: QueryClient) {
  return Promise.all(
    ["today", "occurrence", "ledger", "stats"].map((key) =>
      queryClient.invalidateQueries({ queryKey: [key] }),
    ),
  );
}

export function useCheckIn<T, Proof = void>(send: (proof: Proof) => Promise<T>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSuccess: () =>
      Promise.all([
        refreshTask(queryClient),
        queryClient.invalidateQueries({ queryKey: ["attempts"] }),
      ]),
  });
}
