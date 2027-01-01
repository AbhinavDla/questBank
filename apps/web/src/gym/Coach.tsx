import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api/client";
import { useMe } from "../auth/useMe";

/** Answers from your own numbers. Only there when AI is turned on. */
export function Coach() {
  const ai = useMe().data?.ai_enabled ?? false;
  const [question, setQuestion] = useState("");
  const ask = useMutation({
    mutationFn: async () =>
      (await api.POST("/me/coach", { body: { question } })).data!.answer,
  });
  if (!ai) return null;
  return (
    <form
      className="card"
      onSubmit={(event) => {
        event.preventDefault();
        ask.mutate();
      }}
    >
      <label>
        Ask about your training
        <input
          value={question}
          minLength={3}
          maxLength={300}
          required
          placeholder="Is my bench press getting better?"
          onChange={(event) => setQuestion(event.target.value)}
        />
      </label>
      {ask.isError && <p role="alert">{ask.error.message}</p>}
      {ask.data && <p className="whitespace-pre-line">{ask.data}</p>}
      <button className="quiet" disabled={ask.isPending}>
        {ask.isPending ? "Looking at your numbers…" : "Ask"}
      </button>
    </form>
  );
}
