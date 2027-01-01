import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "../api/client";

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: async () => (await api.GET("/me")).data!,
    // Logged out is an answer, not a glitch: don't retry a 401.
    retry: (count, error) =>
      !(error instanceof ApiError && error.status === 401) && count < 2,
  });
}
