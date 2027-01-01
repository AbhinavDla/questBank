import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { DAYS, METHODS, TASK_TYPES } from "./labels";
import { useDebounced } from "./useDebounced";

type Quest = components["schemas"]["QuestOut"];
type QuestBody = components["schemas"]["QuestIn"];

const schema = z.object({
  title: z.string().trim().min(1, "Give it a name").max(80, "Keep it under 80 letters"),
  days: z.array(z.string()).min(1, "Pick at least one day"),
  task_type: z.string(), // "" means: let the app guess
  verification_method: z.string(),
  target_count: z.string().regex(/^(|[1-9]\d?|1\d\d|2[0-3]\d|240)$/, "A whole number from 1 to 240"),
});
type QuestFormValues = z.infer<typeof schema>;

export function QuestForm(props: { quest?: Quest; onSaved: () => void }) {
  const { quest, onSaved } = props;
  const queryClient = useQueryClient();
  const { register, handleSubmit, formState, control } = useForm<QuestFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      title: quest?.title ?? "",
      days: quest?.days_of_week.map(String) ?? [],
      task_type: quest?.task_type ?? "",
      verification_method: quest?.verification_method ?? "",
      target_count: quest?.target_count?.toString() ?? "",
    },
  });
  const { errors } = formState;
  const title = useDebounced(useWatch({ control, name: "title" }).trim());
  const guess = useQuery({
    queryKey: ["guess", title],
    queryFn: async () =>
      (await api.GET("/task-types/detect", { params: { query: { title } } })).data!,
    enabled: !quest && title.length > 0 && title.length <= 80,
  });
  const guessed = (label?: string) => (label ? `${label} (from the title)` : "From the title");

  const save = useMutation({
    mutationFn: async (form: QuestFormValues) => {
      const body = toBody(form);
      if (!quest) return api.POST("/quests", { body });
      return api.PATCH("/quests/{quest_id}", {
        params: { path: { quest_id: quest.id } },
        body,
      });
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["quests"] }),
        queryClient.invalidateQueries({ queryKey: ["today"] }),
      ]);
      onSaved();
    },
  });

  return (
    <form onSubmit={handleSubmit((form) => save.mutate(form))} noValidate>
      <label>
        Title
        <input placeholder="Apply to 10 internships" {...register("title")} />
      </label>
      {errors.title && <p role="alert">{errors.title.message}</p>}
      <fieldset>
        <legend>Which days?</legend>
        {DAYS.map((name, index) => (
          <label key={name}>
            {/* 1 is Monday, like the API */}
            <input type="checkbox" value={index + 1} {...register("days")} />
            {name}
          </label>
        ))}
      </fieldset>
      {errors.days && <p role="alert">{errors.days.message}</p>}
      <label>
        Type
        <select {...register("task_type")}>
          {!quest && (
            <option value="">{guessed(TASK_TYPES[guess.data?.task_type ?? ""])}</option>
          )}
          {Object.entries(TASK_TYPES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label>
        How do you prove it?
        <select {...register("verification_method")}>
          {!quest && (
            <option value="">
              {guessed(METHODS[guess.data?.verification_method ?? ""])}
            </option>
          )}
          {Object.entries(METHODS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Target or minutes (optional)
        <input
          inputMode="numeric"
          placeholder={guess.data?.target_count?.toString() ?? ""}
          {...register("target_count")}
        />
      </label>
      {errors.target_count && <p role="alert">{errors.target_count.message}</p>}
      {save.isError && <p role="alert">{save.error.message}</p>}
      <button disabled={save.isPending}>Save</button>
    </form>
  );
}

/** Leaves out what the user didn't choose, so the server fills it in. */
function toBody(form: QuestFormValues): QuestBody {
  const body: QuestBody = {
    title: form.title,
    days_of_week: form.days.map(Number),
  };
  if (form.task_type) body.task_type = form.task_type as QuestBody["task_type"];
  if (form.verification_method) {
    body.verification_method =
      form.verification_method as QuestBody["verification_method"];
  }
  if (form.target_count) body.target_count = Number(form.target_count);
  return body;
}
