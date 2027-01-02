import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { gymKey } from "./api";
import { sendWaitingSets, waitingSets } from "./waitingSets";

/** When the app opens, and when the connection comes back. */
export function useSendWaitingSets() {
  const queryClient = useQueryClient();
  useEffect(() => {
    const send = async () => {
      const tasks = new Set(waitingSets().map((set) => set.occurrenceId));
      if (tasks.size === 0 || (await sendWaitingSets()) === 0) return;
      for (const id of tasks) void queryClient.invalidateQueries({ queryKey: gymKey(id) });
    };
    void send();
    window.addEventListener("online", send);
    return () => window.removeEventListener("online", send);
  }, [queryClient]);
}
