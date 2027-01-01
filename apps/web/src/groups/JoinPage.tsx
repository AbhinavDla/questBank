import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router";
import { api } from "../api/client";

/** Behind the login, which brings people back here afterwards. */
export function JoinPage() {
  const { code = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const join = useMutation({
    mutationFn: async () => (await api.POST("/groups/join", { body: { code } })).data!,
    onSuccess: (group) => {
      void queryClient.invalidateQueries({ queryKey: ["groups"] });
      navigate(`/groups/${group.id}`, { replace: true });
    },
  });
  return (
    <section className="grid gap-4">
      <h1 className="mb-0">A friend invited you</h1>
      <p>
        The group sees your name. It sees nothing else until you turn it on, and it never
        sees money, photos or places.
      </p>
      {join.isError && <p role="alert">{join.error.message}</p>}
      <button onClick={() => join.mutate()} disabled={join.isPending}>
        Join the group
      </button>
    </section>
  );
}
