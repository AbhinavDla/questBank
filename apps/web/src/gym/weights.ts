type Lift = { weight: number; reps: number };

/** "72,5" and "72.5" are the same weight. Null: not a weight at all. */
export function parseWeight(text: string): number | null {
  const clean = text.trim().replace(",", ".");
  return /^\d{1,4}(\.\d{1,2})?$/.test(clean) ? Number(clean) : null;
}

/** "70 lb × 12, 12, 12", or "70 lb × 12, 75 lb × 8" when the weight changed. */
export function describeSets(sets: Lift[], unit: string): string {
  const parts = sets.map(({ weight, reps }, i) =>
    sets[i - 1]?.weight === weight ? `${reps}` : `${weight} ${unit} × ${reps}`,
  );
  return parts.join(", ");
}

/** What the target means, in words. */
export function hint(last: Lift[], target: Lift, unit: string): string {
  const heaviest = Math.max(...last.map((set) => set.weight));
  return target.weight > heaviest
    ? `Try ${target.weight} ${unit} today.`
    : `Stay at ${target.weight} ${unit}, aim for ${target.reps} reps or more.`;
}

export function shortDate(day: string): string {
  const options = { day: "numeric", month: "short" } as const;
  return new Date(`${day}T12:00`).toLocaleDateString(undefined, options);
}
