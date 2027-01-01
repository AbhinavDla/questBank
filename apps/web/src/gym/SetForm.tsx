import { useState } from "react";
import { parseWeight } from "./weights";

/** Weight and reps, already filled in, so the usual set is one tap. */
export function SetForm(props: {
  name: string;
  unit: string;
  start: { weight: number; reps: number } | null;
  button: string;
  error?: string;
  onSave: (set: { weight: number; reps: number }) => void;
}) {
  const [weight, setWeight] = useState(props.start ? String(props.start.weight) : "");
  const [reps, setReps] = useState(props.start ? String(props.start.reps) : "");
  const [wrong, setWrong] = useState(false);

  const save = (event: React.SubmitEvent) => {
    event.preventDefault();
    const pounds = parseWeight(weight);
    const count = /^\d{1,3}$/.test(reps.trim()) ? Number(reps) : 0;
    const fine = pounds !== null && count >= 1 && count <= 100;
    setWrong(!fine);
    if (fine) props.onSave({ weight: pounds, reps: count });
  };

  return (
    <form onSubmit={save} className="grid-cols-[1fr_1fr_auto] items-end gap-2">
      <label>
        Weight ({props.unit})
        <input
          aria-label={`${props.name}, weight in ${props.unit}`}
          inputMode="decimal"
          autoComplete="off"
          value={weight}
          onChange={(event) => setWeight(event.target.value)}
        />
      </label>
      <label>
        Reps
        <input
          aria-label={`${props.name}, reps`}
          inputMode="numeric"
          autoComplete="off"
          value={reps}
          onChange={(event) => setReps(event.target.value)}
        />
      </label>
      <button>{props.button}</button>
      {(wrong || props.error) && (
        <p role="alert" className="col-span-3">
          {wrong ? "Use a weight like 72.5, and 1 to 100 reps." : props.error}
        </p>
      )}
    </form>
  );
}
