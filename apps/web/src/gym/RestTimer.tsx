import { useEffect, useState } from "react";
import { clock } from "../checkin/TimerCheckIn";
import { useNow } from "../checkin/useNow";

const KEY = "rest-seconds";

/** Counts to a moment, not down in steps: a phone that sleeps still gets it right. */
export function RestTimer({ startedAt, onStop }: { startedAt: number; onStop: () => void }) {
  const [seconds, setSeconds] = useState(() => Number(localStorage.getItem(KEY)) || 90);
  const now = useNow();
  const left = Math.max(0, Math.ceil((startedAt + seconds * 1000 - now) / 1000));
  const over = left === 0;

  useEffect(() => {
    if (over) navigator.vibrate?.(300); // iPhones can't, and just skip it
  }, [over]);

  const change = (by: number) => {
    const next = Math.max(15, seconds + by);
    localStorage.setItem(KEY, String(next));
    setSeconds(next);
  };

  return (
    <div className="border-line bg-card sticky top-2 z-10 mb-4 flex items-center gap-2 rounded-xl border p-2 pl-4">
      <span role="timer" className="flex-1 font-semibold tabular-nums">
        {over ? "Rest is over" : `Rest ${clock(left)}`}
      </span>
      <button className="quiet" aria-label="15 seconds less" onClick={() => change(-15)}>
        −15
      </button>
      <button className="quiet" aria-label="15 seconds more" onClick={() => change(15)}>
        +15
      </button>
      <button className="plain" onClick={onStop}>
        Stop
      </button>
    </div>
  );
}
