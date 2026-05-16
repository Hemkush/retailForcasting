import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { ForecastActual, ForecastOverride } from "../types/api";

export function useOverrides(storeId?: string, itemId?: string) {
  return useQuery<ForecastOverride[]>({
    queryKey: ["overrides", storeId, itemId],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/overrides", {
        params: { store_id: storeId, item_id: itemId },
      });
      return data;
    },
    enabled: Boolean(storeId && itemId),
    staleTime: 30_000,
  });
}

export interface SubmitOverrideParams {
  item_id: string;
  store_id: string;
  override_date: string;
  override_value: number;
  reason: string;
  notes?: string;
}

export function useSubmitOverride() {
  const qc = useQueryClient();
  return useMutation<ForecastOverride, Error, SubmitOverrideParams>({
    mutationFn: async (body) => {
      const { data } = await apiClient.post("/api/v1/overrides", body);
      return data;
    },
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["forecasts", vars.store_id, vars.item_id] });
      qc.invalidateQueries({ queryKey: ["overrides", vars.store_id, vars.item_id] });
    },
  });
}

export function useForecastActuals(storeId?: string, itemId?: string, days = 28) {
  return useQuery<ForecastActual[]>({
    queryKey: ["actuals", storeId, itemId, days],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/forecasts/actuals", {
        params: { store_id: storeId, item_id: itemId, days },
      });
      return data;
    },
    enabled: Boolean(storeId && itemId),
    staleTime: 60_000,
  });
}
