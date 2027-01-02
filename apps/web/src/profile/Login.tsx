import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";

/** Your email and password. Both ask for the password you have now. */
export function Login({ email, hasPassword }: { email: string; hasPassword: boolean }) {
  if (!hasPassword) {
    return (
      <section>
        <h2>Logging in</h2>
        <p>
          You log in with Google, as {email}. To change your email or delete your account,
          first <Link to="/forgot-password">set a password</Link>.
        </p>
      </section>
    );
  }
  return (
    <section>
      <h2>Logging in</h2>
      <p className="text-muted mb-3">You log in as {email}.</p>
      <details>
        <summary className="min-h-11 content-center">Change my email</summary>
        <NewEmail />
      </details>
      <details>
        <summary className="min-h-11 content-center">Change my password</summary>
        <NewPassword />
      </details>
    </section>
  );
}

function NewEmail() {
  const [password, setPassword] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const ask = useMutation({
    mutationFn: () => api.POST("/me/email", { body: { password, new_email: newEmail } }),
  });
  if (ask.isSuccess) {
    return (
      <p role="status">
        If nobody uses {newEmail} yet, we sent a link there. Your email changes once you
        open it.
      </p>
    );
  }
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        ask.mutate();
      }}
    >
      <label>
        New email
        <input
          type="email"
          autoComplete="email"
          required
          value={newEmail}
          onChange={(e) => setNewEmail(e.target.value)}
        />
      </label>
      <Password label="Password" value={password} onChange={setPassword} />
      {ask.isError && <p role="alert">{ask.error.message}</p>}
      <button disabled={ask.isPending}>Send the link</button>
    </form>
  );
}

function NewPassword() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const save = useMutation({
    mutationFn: () =>
      api.POST("/me/password", { body: { current_password: current, new_password: next } }),
    onSuccess: () => {
      setCurrent("");
      setNext("");
    },
  });
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <Password label="Current password" value={current} onChange={setCurrent} />
      <label>
        New password, at least 10 characters
        <input
          type="password"
          autoComplete="new-password"
          required
          minLength={10}
          maxLength={128}
          value={next}
          onChange={(e) => setNext(e.target.value)}
        />
      </label>
      {save.isError && <p role="alert">{save.error.message}</p>}
      {save.isSuccess && (
        <p role="status">Changed. Your other devices have to log in again.</p>
      )}
      <button disabled={save.isPending}>Change it</button>
    </form>
  );
}

function Password(props: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {props.label}
      <input
        type="password"
        autoComplete="current-password"
        required
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
      />
    </label>
  );
}
