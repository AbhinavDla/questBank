import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { parseDollars } from "./money";

export function DepositForm() {
  const queryClient = useQueryClient();
  const [amount, setAmount] = useState("");
  const [key, setKey] = useState(() => crypto.randomUUID());
  const cents = parseDollars(amount);

  const deposit = useMutation({
    mutationFn: (amount_cents: number) =>
      api.POST("/wallet/deposits", {
        params: { header: { "Idempotency-Key": key } },
        body: { amount_cents },
      }),
    onSuccess: () => {
      setKey(crypto.randomUUID());
      setAmount("");
      return queryClient.invalidateQueries({ queryKey: ["ledger"] });
    },
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (cents !== null) deposit.mutate(cents);
      }}
    >
      <p className="text-muted text-sm">
        QuestBank doesn't hold real money. Move this amount into a savings account you
        won't touch.
      </p>
      <label>
        Money to set aside
        <input
          inputMode="decimal"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
        />
      </label>
      {amount !== "" && cents === null && (
        <p role="alert">Enter an amount like 60 or 60.50</p>
      )}
      {deposit.isError && <p role="alert">{deposit.error.message}</p>}
      <button disabled={cents === null || deposit.isPending}>Add to my wallet</button>
    </form>
  );
}
