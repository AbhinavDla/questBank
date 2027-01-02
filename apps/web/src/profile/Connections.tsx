import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, API_URL } from "../api/client";

export function useConnections() {
  return useQuery({
    queryKey: ["connections"],
    queryFn: async () => (await api.GET("/me/connections")).data!,
  });
}

/** Everything outside QuestBank that we may look at, in one place. */
export function Connections({ leetcode }: { leetcode: string }) {
  const queryClient = useQueryClient();
  const connections = useConnections();
  const disconnect = useMutation({
    mutationFn: () => api.DELETE("/me/google-calendar"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["connections"] }),
  });
  if (!connections.data) return null;
  const { google_available, google_email, calendar_connected } = connections.data;
  return (
    <section>
      <h2>Connected accounts</h2>
      <dl className="card grid gap-3">
        <div>
          <dt>LeetCode</dt>
          <dd className="text-base">{leetcode || "No username yet. Add it above."}</dd>
        </div>
        {google_available && (
          <div className="grid gap-2">
            <dt>Google Calendar, read only</dt>
            <dd className="text-base">
              {calendar_connected ? `Connected as ${google_email}` : "Not connected"}
            </dd>
            {calendar_connected ? (
              <button
                className="quiet"
                onClick={() => disconnect.mutate()}
                disabled={disconnect.isPending}
              >
                Disconnect
              </button>
            ) : (
              <ConnectCalendar />
            )}
            {disconnect.isError && <p role="alert">{disconnect.error.message}</p>}
          </div>
        )}
      </dl>
    </section>
  );
}

export function ConnectCalendar() {
  return <a href={`${API_URL}/me/google-calendar/start`}>Connect Google Calendar</a>;
}
