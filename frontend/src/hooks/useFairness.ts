import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { FairnessResponse } from "../types/api";

export type FairnessPeriod = "7d" | "14d" | "30d" | "60d" | "90d";

export function useFairness(period: FairnessPeriod = "30d") {
  return useQuery<FairnessResponse>({
    queryKey: ["fairness", period],
    queryFn: () =>
      apiClient.get<FairnessResponse>(`/api/v1/fairness?period=${period}`).then((r) => r.data),
    staleTime: 60_000,
  });
}
