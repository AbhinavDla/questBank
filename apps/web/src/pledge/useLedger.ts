import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { components } from "../api/schema";

export type Ledger = components["schemas"]["SummaryOut"];
export type Pledge = components["schemas"]["PledgeOut"];

export function useLedger() {
  return useQuery({
    queryKey: ["ledger", "summary"],
    queryFn: async () => (await api.GET("/ledger/summary")).data!,
  });
}

export function usePledges() {
  return useQuery({
    queryKey: ["ledger", "pledges"],
    queryFn: async () => (await api.GET("/pledges")).data!,
  });
}
