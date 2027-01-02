import { useEffect } from "react";

/** Keeps the phone awake while this is on screen. Not every browser can do it. */
export function useScreenOn() {
  useEffect(() => {
    let lock: WakeLockSentinel | undefined;
    let closed = false;
    navigator.wakeLock?.request("screen").then(
      (given) => {
        if (closed) void given.release();
        else lock = given;
      },
      () => {}, // a low battery can refuse it, and that's fine
    );
    return () => {
      closed = true;
      void lock?.release();
    };
  }, []);
}
