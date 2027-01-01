import { useInfiniteQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "./money";

type Transaction = components["schemas"]["TransactionOut"];

export const ACCOUNTS: Record<string, string> = {
  external: "outside",
  wallet: "wallet",
  locked: "locked",
  at_risk: "on hold",
  earned_back: "earned back",
  forfeited: "forfeited",
  rollover_pending: "waiting for the next pledge",
};

export function History() {
  const history = useInfiniteQuery({
    queryKey: ["ledger", "history"],
    queryFn: async ({ pageParam: cursor }) =>
      (await api.GET("/ledger/transactions", { params: { query: { cursor } } })).data!,
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next_cursor,
  });
  if (history.isPending) return <p role="status">Loading…</p>;
  if (history.isError) return <p role="alert">{history.error.message}</p>;
  return (
    <>
      <ul className="divide-line divide-y">
        {history.data.pages
          .flatMap((page) => page.items)
          .map((row) => (
            <HistoryRow key={row.id} row={row} />
          ))}
      </ul>
      {history.hasNextPage && (
        <button
          className="quiet w-full"
          disabled={history.isFetchingNextPage}
          onClick={() => history.fetchNextPage()}
        >
          Show more
        </button>
      )}
    </>
  );
}

function HistoryRow({ row }: { row: Transaction }) {
  // The smallest amount comes first: that's the account the money left.
  const from = row.entries[0];
  const to = row.entries[row.entries.length - 1];
  return (
    <li className="flex justify-between gap-4 py-3">
      <div>
        <p>{row.description}</p>
        <p className="text-muted text-sm">
          {new Date(row.created_at).toLocaleDateString()}, {ACCOUNTS[from.account]} to{" "}
          {ACCOUNTS[to.account]}
        </p>
      </div>
      <span className="tabular-nums">{formatCents(to.amount_cents)}</span>
    </li>
  );
}
