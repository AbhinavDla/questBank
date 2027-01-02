import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { GoogleProblem } from "../auth/GoogleButton";
import { ConnectCalendar, useConnections } from "../profile/Connections";
import { DAYS } from "./labels";

type Suggestion = components["schemas"]["SuggestionOut"];
type Body = components["schemas"]["Body_suggest_calendar_suggestions_post"];

export function ImportPage() {
  const [link, setLink] = useState("");
  const [file, setFile] = useState<File>();
  const read = useMutation({
    mutationFn: async () => {
      const form = new FormData();
      if (link) form.set("link", link);
      else if (file) form.set("file", file);
      const body = form as unknown as Body;
      return (await api.POST("/calendar/suggestions", { body })).data!;
    },
  });
  const connected = useConnections().data;
  const google = useMutation({
    mutationFn: async () => (await api.POST("/me/google-calendar/suggestions")).data!,
  });
  const found = google.data ?? read.data;
  return (
    <section>
      <h1>Import from your calendar</h1>
      <p className="mb-4">
        We look at the next two weeks and suggest what could be a quest. Nothing is added
        without your tap, and we keep neither the link nor the events.
      </p>
      <GoogleProblem />
      {connected?.google_available && (
        <div className="card mb-6 grid gap-2">
          <p className="font-medium">Google Calendar</p>
          {connected.calendar_connected ? (
            <button onClick={() => google.mutate()} disabled={google.isPending}>
              Read my Google Calendar
            </button>
          ) : (
            <ConnectCalendar />
          )}
          {google.isError && (
            <p role="alert">
              {google.error.message}. <ConnectCalendar />
            </p>
          )}
        </div>
      )}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          read.mutate();
        }}
      >
        <label>
          Your calendar's private link
          <input
            value={link}
            placeholder="webcal://"
            autoCapitalize="none"
            onChange={(e) => setLink(e.target.value)}
          />
        </label>
        <label>
          Or a calendar file (.ics)
          <input
            type="file"
            accept=".ics,text/calendar"
            onChange={(e) => setFile(e.target.files?.[0])}
          />
        </label>
        {read.isError && <p role="alert">{read.error.message}</p>}
        <button disabled={(!link && !file) || read.isPending}>Read my calendar</button>
      </form>
      {found?.length === 0 && <p>There's nothing in the next two weeks.</p>}
      <ul className="mt-6 grid gap-3">
        {found?.map((one) => (
          <Found key={one.title} found={one} />
        ))}
      </ul>
    </section>
  );
}

function Found({ found }: { found: Suggestion }) {
  const queryClient = useQueryClient();
  const add = useMutation({
    mutationFn: () =>
      api.POST("/quests", {
        body: { title: found.title, days_of_week: found.days_of_week },
      }),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["quests"] }),
        queryClient.invalidateQueries({ queryKey: ["today"] }),
      ]),
  });
  return (
    <li className="card flex items-center justify-between gap-4">
      <div>
        <p className="font-medium">{found.title}</p>
        <p className="text-muted text-sm">
          {found.days_of_week.map((n) => DAYS[n - 1]).join(" ")}
          {found.is_habit && ", looks like a habit"}
        </p>
        {add.isError && <p role="alert">{add.error.message}</p>}
      </div>
      {found.added || add.isSuccess ? (
        <span className="text-brand text-sm font-semibold">Added</span>
      ) : (
        <button className="quiet" onClick={() => add.mutate()} disabled={add.isPending}>
          Add as quest
        </button>
      )}
    </li>
  );
}
