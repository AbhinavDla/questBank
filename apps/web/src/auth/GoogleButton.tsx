import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { api, API_URL } from "../api/client";

const PROBLEMS: Record<string, string> = {
  google_use_password:
    "This email already has an account. Log in with your password, or choose “Forgot your password?”.",
  google_taken: "That Google account belongs to another QuestBank user.",
  google_unavailable: "Google isn't answering. Try again in a minute.",
  calendar_refused: "QuestBank can't see your calendar. Connect again, and tick the calendar box.",
  not_authenticated: "You were logged out on the way. Log in, and try again.",
};

/** What went wrong at Google. The address only carries a code, never our text. */
export function GoogleProblem() {
  const problem = useSearchParams()[0].get("problem");
  if (!problem) return null;
  return (
    <p role="alert">{PROBLEMS[problem] ?? "That didn't work. Try it once more."}</p>
  );
}

/** A link, because the whole page goes to Google and comes back. */
export function GoogleButton() {
  const options = useQuery({
    queryKey: ["auth-options"],
    queryFn: async () => (await api.GET("/auth/options")).data!,
    staleTime: Infinity,
  });
  if (!options.data?.google) return null;
  const about = new URLSearchParams({
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    units: navigator.language === "en-US" ? "lb" : "kg",
  });
  return (
    <a
      href={`${API_URL}/auth/google/start?${about}`}
      className="quiet mt-4 grid min-h-11 place-items-center rounded-lg px-4 font-medium no-underline"
    >
      Continue with Google
    </a>
  );
}
