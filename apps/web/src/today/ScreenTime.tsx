import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";

const IPHONE = [
  "Open Settings, then Screen Time, then App Limits.",
  "Tap Add Limit and choose Social, Entertainment and Games.",
  "Set the time, turn on Block at End of Limit, and tap Add.",
];
const ANDROID = [
  "Open Settings, then Digital Wellbeing & parental controls.",
  "Open Dashboard, and tap the timer next to each social, video and game app.",
  "Set the time for each app.",
];

/** Yesterday decides about today. A web app can't block other apps, so it says so. */
export function ScreenTime() {
  const queryClient = useQueryClient();
  const policy = useQuery({
    queryKey: ["today", "screen-time"], // refreshed with everything else on Today
    queryFn: async () => (await api.GET("/me/screen-time-policy")).data ?? null,
  });
  const confirm = useMutation({
    mutationFn: () => api.POST("/me/screen-time-policy/confirmations"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["today"] }),
  });
  if (!policy.data) return null;
  const { limit_minutes, lifted_at, reason, applies, set_confirmed_at, never_limited } =
    policy.data;
  if (lifted_at && applies) {
    return (
      <p className="card mb-6" role="status">
        Unlimited again. You can remove today's limit on your phone.
      </p>
    );
  }
  if (limit_minutes === null) return null;
  if (!applies) {
    return (
      <p className="text-muted mb-6 text-sm">
        With screen time at stake, today's limit would be {limit_minutes} minutes.{" "}
        {reason}.
      </p>
    );
  }
  const steps = /iPhone|iPad|Mac/.test(navigator.userAgent) ? IPHONE : ANDROID;
  return (
    <div className="card mb-6 grid gap-2">
      <p className="font-semibold">Entertainment limit today: {limit_minutes} minutes</p>
      <p>{reason}. Finish today's tasks and yesterday's makeups to lift it.</p>
      <details>
        <summary className="min-h-11 content-center">How do I set this?</summary>
        <ol className="list-decimal pl-5">
          {steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p className="text-muted mt-2 text-sm">
          Never limit {never_limited.join(", ")}. QuestBank can't block apps itself. This
          part is between you and your phone.
        </p>
      </details>
      {set_confirmed_at ? (
        <p className="text-muted text-sm">You've set it on your phone.</p>
      ) : (
        <button onClick={() => confirm.mutate()} disabled={confirm.isPending}>
          I set it
        </button>
      )}
    </div>
  );
}
