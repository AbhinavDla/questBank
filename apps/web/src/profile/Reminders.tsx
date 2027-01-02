import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { currentDevice, turnOff, turnOn, whyNot } from "./push";

/** One in the evening if something is still open, one in the morning about a limit. */
export function Reminders() {
  const queryClient = useQueryClient();
  const reminders = useQuery({
    queryKey: ["reminders"],
    queryFn: async () => ({
      ...(await api.GET("/me/reminders")).data!,
      here: (await currentDevice()) !== null,
    }),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["reminders"] });
  const change = useMutation({
    mutationFn: (key: string | null) => (key ? turnOn(key) : turnOff()),
    onSettled: refresh,
  });
  const time = useMutation({
    mutationFn: (remind_at: string) => api.PATCH("/me", { body: { remind_at } }),
    onSettled: refresh,
  });
  const test = useMutation({ mutationFn: () => api.POST("/me/reminders/test") });

  if (!reminders.data?.public_key) return null; // the server has no key for it
  const { public_key, here, remind_at } = reminders.data;
  const problem = whyNot();
  return (
    <section>
      <h2>Reminders</h2>
      <p className="text-muted mb-3">
        In the evening, if something is still open. In the morning, if there's a
        screen-time limit. Never more than that.
      </p>
      {problem ? (
        <p>{problem}</p>
      ) : (
        <div className="grid gap-3">
          <button
            className={here ? "quiet" : ""}
            onClick={() => change.mutate(here ? null : public_key)}
            disabled={change.isPending}
          >
            {here ? "Turn off on this device" : "Turn on for this device"}
          </button>
          {change.isError && <p role="alert">{change.error.message}</p>}
          {here && (
            <>
              <label>
                Evening reminder at
                <input
                  type="time"
                  min="06:00"
                  max="23:30"
                  step="900"
                  defaultValue={remind_at.slice(0, 5)}
                  onBlur={(e) => e.target.value && time.mutate(e.target.value)}
                />
              </label>
              {time.isError && <p role="alert">Pick a time from 6:00 to 23:30.</p>}
              <button
                className="plain"
                onClick={() => test.mutate()}
                disabled={test.isPending}
              >
                Send me a test
              </button>
              {test.isSuccess && <p role="status">On its way.</p>}
              {test.isError && <p role="alert">{test.error.message}</p>}
            </>
          )}
        </div>
      )}
    </section>
  );
}
