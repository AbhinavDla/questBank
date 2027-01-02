import { useSyncExternalStore } from "react";
import { ApiError } from "../api/client";
import { saveSet, type GymView, type NewSet } from "./api";

/** Sets that couldn't be sent yet. On the phone's disk, so closing the app is fine. */
export type WaitingSet = NewSet & { id: string; occurrenceId: string };

const KEY = "waiting-sets";
const NONE: WaitingSet[] = [];
const listeners = new Set<() => void>();
let cached: { text: string | null; sets: WaitingSet[] } = { text: null, sets: NONE };

/** The same list again until it changes, because React compares with ===. */
export function waitingSets(): WaitingSet[] {
  const text = localStorage.getItem(KEY);
  if (text !== cached.text) cached = { text, sets: text ? JSON.parse(text) : NONE };
  return cached.sets;
}

function write(sets: WaitingSet[]) {
  if (sets.length) localStorage.setItem(KEY, JSON.stringify(sets));
  else localStorage.removeItem(KEY);
  listeners.forEach((tell) => tell());
}

export const keepForLater = (set: WaitingSet) => write([...waitingSets(), set]);
export const forgetWaitingSets = () => write([]);

export function useWaitingSets(): WaitingSet[] {
  return useSyncExternalStore((tell) => {
    listeners.add(tell);
    return () => listeners.delete(tell);
  }, waitingSets);
}

let sending: Promise<number> | null = null;

/** In the order they were done. Each has its own ID, so twice is no problem. */
export function sendWaitingSets(): Promise<number> {
  sending ??= sendAll().finally(() => (sending = null));
  return sending;
}

async function sendAll(): Promise<number> {
  let sent = 0;
  for (const { occurrenceId, ...set } of waitingSets()) {
    try {
      await saveSet(occurrenceId)(set);
      sent += 1;
    } catch (error) {
      // Still no connection, or the server is down: later. A "no" stays a "no".
      if (!(error instanceof ApiError) || error.status >= 500) break;
    }
    write(waitingSets().filter((other) => other.id !== set.id));
  }
  return sent;
}

/** What the server knows, and what it doesn't know yet. */
export function withWaiting(view: GymView, occurrenceId: string, sets: WaitingSet[]) {
  const mine = sets.filter((set) => set.occurrenceId === occurrenceId);
  if (mine.length === 0) return view;
  return {
    ...view,
    exercises: view.exercises.map((exercise) => ({
      ...exercise,
      sets: [
        ...exercise.sets.filter(({ id }) => !mine.some((set) => id.endsWith(set.id))),
        ...mine
          .filter((set) => set.exercise_id === exercise.id)
          .map(({ id, weight, reps }) => ({ id: `waiting-${id}`, weight, reps })),
      ],
    })),
  };
}
