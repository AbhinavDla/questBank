import { useEffect, useState } from "react";

/** The latest value, once it has stopped changing for a moment. */
export function useDebounced<T>(value: T, ms = 300): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(timer); // a new letter cancels the old timer
  }, [value, ms]);
  return settled;
}
