import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router";
import { api } from "../api/client";

/** Opened from the email. The secret is after the "#", so no server logs it. */
export function ResetPasswordPage() {
  const token = useLocation().hash.slice(1);
  const queryClient = useQueryClient();
  const [password, setPassword] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.POST("/auth/password-reset/confirm", { body: { token, password } }),
    onSuccess: () => queryClient.clear(), // we were logged out everywhere
  });
  return (
    <main className="mx-auto max-w-sm px-4 py-12">
      <h1>Set a new password</h1>
      {save.isSuccess ? (
        <p role="status">
          Your password is changed, and every device is logged out.{" "}
          <Link to="/login">Log in</Link>
        </p>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            save.mutate();
          }}
        >
          <label>
            New password, at least 10 characters
            <input
              type="password"
              autoComplete="new-password"
              required
              minLength={10}
              maxLength={128}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {save.isError && (
            <p role="alert">
              {save.error.message} <Link to="/forgot-password">Get a new link</Link>
            </p>
          )}
          <button disabled={save.isPending}>Save</button>
        </form>
      )}
    </main>
  );
}
