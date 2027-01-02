import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { api } from "../api/client";

/** A button and not an automatic call: mail programs open links to scan them. */
export function ConfirmEmailPage() {
  const token = useLocation().hash.slice(1);
  const queryClient = useQueryClient();
  const confirm = useMutation({
    mutationFn: () => api.POST("/auth/email/confirm", { body: { token } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["me"] }),
  });
  return (
    <main className="mx-auto max-w-sm px-4 py-12">
      <h1>Your new email</h1>
      {confirm.isSuccess ? (
        <p role="status">
          Done. Use this address to log in from now on. <Link to="/today">Open QuestBank</Link>
        </p>
      ) : (
        <>
          {confirm.isError && <p role="alert">{confirm.error.message}</p>}
          <button onClick={() => confirm.mutate()} disabled={confirm.isPending}>
            Use this address
          </button>
        </>
      )}
    </main>
  );
}
