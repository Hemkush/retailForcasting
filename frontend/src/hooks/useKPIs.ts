import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { KPIResponse } from "../types/api";

export type KPIPeriod = "7d" | "14d" | "30d" | "60d" | "90d";

export function useKPIs(period: KPIPeriod = "30d") {
  return useQuery<KPIResponse>({
    queryKey: ["kpis", period],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/kpis", { params: { period } });
      return data;
    },
  });
}
