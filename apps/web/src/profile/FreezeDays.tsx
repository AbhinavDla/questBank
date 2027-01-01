import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { refreshTask } from "../checkin/useCheckIn";

export function FreezeDays() {
  const queryClient = useQueryClient();
  const [day, setDay] = useState("");
  const freezes = useQuery({
    queryKey: ["freezes"],
    queryFn: async () => (await api.GET("/me/freeze-days")).data!,
  });
  const freeze = useMutation({
    mutationFn: async () => (await api.POST("/me/freeze-days", { body: { day } })).data!,
    onSuccess: (data) => {
      queryClient.setQueryData(["freezes"], data);
      setDay("");
      return refreshTask(queryClient);
    },
  });
  return (
    <section className="mt-8">
      <h2>Freeze days</h2>
      <p className="text-muted mb-4">
        A day off, set by the night before. It can't be taken back. You have{" "}
        {freezes.data?.left_this_month ?? 2} left this month.
      </p>
      {!!freezes.data?.upcoming.length && (
        <p className="mb-4">Coming up: {freezes.data.upcoming.join(", ")}</p>
      )}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          freeze.mutate();
        }}
      >
        <label>
          Day
          <input type="date" value={day} onChange={(e) => setDay(e.target.value)} />
        </label>
        {freeze.isError && <p role="alert">{freeze.error.message}</p>}
        <button className="quiet" disabled={!day || freeze.isPending}>
          Freeze this day
        </button>
      </form>
    </section>
  );
}
