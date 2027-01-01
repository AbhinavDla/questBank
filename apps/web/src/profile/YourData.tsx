import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { api, API_URL } from "../api/client";

/** Take everything with you, or make it disappear. */
export function YourData() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const erase = useMutation({
    mutationFn: () => api.POST("/me/delete", { body: { password } }),
    onSuccess: () => {
      queryClient.clear();
      navigate("/login", { replace: true });
    },
  });
  return (
    <section>
      <h2>Your data</h2>
      <p>
        {/* A plain link: the browser sends the login cookie and saves the file */}
        <a href={`${API_URL}/me/export`} download>
          Download everything as a file
        </a>
      </p>
      <details className="mt-3">
        <summary className="min-h-11 content-center">Delete my account</summary>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            erase.mutate();
          }}
        >
          <p>
            Your name, email, photos, tasks, workouts and groups are deleted at once, and
            nobody can bring them back. Only amounts stay, without your name.
          </p>
          <label>
            Your password
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          {erase.isError && <p role="alert">{erase.error.message}</p>}
          <button disabled={erase.isPending}>Delete it for good</button>
        </form>
      </details>
    </section>
  );
}
