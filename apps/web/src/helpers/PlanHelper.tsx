import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { METHODS } from "../quests/labels";

type View = components["schemas"]["GeneralView"];

/** For any task: a plan with steps to tick, or three tips that always help. */
export function PlanHelper(props: {
  occurrenceId: string;
  questId: string;
  method: string;
  view: View;
}) {
  const { view, method } = props;
  const queryClient = useQueryClient();
  const key = ["helper", props.occurrenceId];
  const ai = useMe().data?.ai_enabled ?? false;
  const path = { occurrence_id: props.occurrenceId };
  const show = (next: View) => queryClient.setQueryData(key, next);

  const make = useMutation({
    mutationFn: async () =>
      (await api.POST("/occurrences/{occurrence_id}/plan", { params: { path } })).data!,
    onSuccess: show,
  });
  const tick = useMutation({
    mutationFn: async ({ number, done }: { number: number; done: boolean }) =>
      (
        await api.PATCH("/occurrences/{occurrence_id}/plan/steps/{number}", {
          params: { path: { ...path, number } },
          body: { done },
        })
      ).data!,
    onSuccess: show,
  });
  const error = make.error ?? tick.error;
  const { plan } = view;
  return (
    <section className="grid justify-items-start gap-3">
      {plan ? (
        <>
          <ul>
            {plan.steps.map((step, number) => (
              <li key={step.text}>
                <label>
                  <input
                    type="checkbox"
                    checked={step.done}
                    disabled={tick.isPending}
                    onChange={(e) => tick.mutate({ number, done: e.target.checked })}
                  />
                  {step.text}
                </label>
              </li>
            ))}
          </ul>
          {plan.links.length > 0 && (
            <ul className="list-disc pl-5">
              {plan.links.map(({ title, url }) => (
                <li key={url}>
                  <a href={url} target="_blank" rel="noreferrer">
                    {title}
                  </a>{" "}
                  <span className="text-muted text-sm">({new URL(url).hostname})</span>
                </li>
              ))}
            </ul>
          )}
          {plan.proof !== method && (
            <p className="text-muted text-sm">
              {METHODS[plan.proof]} might be a better proof. {plan.proof_reason.replace(/\.$/, "")}.{" "}
              <Link to={`/quests/${props.questId}`}>Change it</Link>
            </p>
          )}
        </>
      ) : (
        <ul className="list-disc pl-5">
          {view.tips.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      )}
      {error && <p role="alert">{error.message}</p>}
      {ai && (
        <button className="quiet" onClick={() => make.mutate()} disabled={make.isPending}>
          {make.isPending ? "Looking for good guides…" : plan ? "Another plan" : "Make me a plan"}
        </button>
      )}
    </section>
  );
}
