import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router";
import { api } from "../api/client";
import { DAYS, METHODS, TASK_TYPES } from "./labels";
import { QuestForm } from "./QuestForm";
// The most that one page can hold. Nobody has 100 habits.
const ALL = { params: { query: { limit: 100 } } };

export function QuestsPage() {
  const quests = useQuery({
    queryKey: ["quests"],
    queryFn: async () => (await api.GET("/quests", ALL)).data!.items,
  });
  if (quests.isPending) return <p role="status">Loading…</p>;
  if (quests.isError) return <p role="alert">{quests.error.message}</p>;
  return (
    <section>
      <h1>Quests</h1>
      <p className="flex flex-wrap gap-x-6">
        <Link to="/quests/new">Create a quest</Link>
        <Link to="/quests/import">Import from my calendar</Link>
      </p>
      <ul className="mt-4 grid gap-3">
        {quests.data.map((quest) => (
          <li key={quest.id} className="card">
            <Link to={`/quests/${quest.id}`} className="font-medium">
              {quest.title}
            </Link>
            <p className="text-muted text-sm">
              {TASK_TYPES[quest.task_type]}, {METHODS[quest.verification_method]},{" "}
              {quest.days_of_week.map((n) => DAYS[n - 1]).join(" ")}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function NewQuestPage() {
  const navigate = useNavigate();
  return (
    <section>
      <h1>New quest</h1>
      <QuestForm onSaved={() => navigate("/today")} />
    </section>
  );
}

export function EditQuestPage() {
  const { id = "" } = useParams();
  const params = { path: { quest_id: id } };
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const quest = useQuery({
    queryKey: ["quests", id],
    queryFn: async () => (await api.GET("/quests/{quest_id}", { params })).data!,
  });
  const archive = useMutation({
    mutationFn: () => api.POST("/quests/{quest_id}/archive", { params }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["quests"] }),
        queryClient.invalidateQueries({ queryKey: ["today"] }),
      ]);
      navigate("/quests");
    },
  });
  if (quest.isPending) return <p role="status">Loading…</p>;
  if (quest.isError) return <p role="alert">{quest.error.message}</p>;
  return (
    <section>
      <h1>{quest.data.title}</h1>
      <p className="text-muted mb-6">
        {quest.data.stats.percent === null
          ? "No finished days yet."
          : `${quest.data.stats.percent}% done. Streak ${quest.data.stats.current_streak}, best ${quest.data.stats.best_streak}.`}
      </p>
      {quest.data.days_without_log > 0 && (
        <p className="text-muted mb-6">
          No workout logged on {quest.data.days_without_log}{" "}
          {quest.data.days_without_log === 1 ? "day" : "days"} that you marked done.
        </p>
      )}
      <QuestForm quest={quest.data} onSaved={() => navigate("/quests")} />
      {archive.isError && <p role="alert">{archive.error.message}</p>}
      <button className="plain mt-4" onClick={() => archive.mutate()}>
        Archive this quest
      </button>
    </section>
  );
}
