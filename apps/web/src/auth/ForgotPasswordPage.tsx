import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const ask = useMutation({
    mutationFn: () => api.POST("/auth/password-reset", { body: { email } }),
  });
  return (
    <main className="mx-auto max-w-sm px-4 py-12">
      <h1>Forgot your password?</h1>
      {ask.isSuccess ? (
        // The same words for every address: this page must not tell who has an account
        <p role="status">
          If that email has an account, we sent a link. It works for 30 minutes.
        </p>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            ask.mutate();
          }}
        >
          <label>
            Email
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          {ask.isError && <p role="alert">{ask.error.message}</p>}
          <button disabled={ask.isPending}>Send me a link</button>
        </form>
      )}
      <p className="mt-6 text-sm">
        <Link to="/login">Back to log in</Link>
      </p>
    </main>
  );
}
