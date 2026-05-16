import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { AccuracyResponse, ForecastResponse } from "../types/api";

export function useForecasts(storeId: string, itemId: string, horizon = 28) {
  return useQuery<ForecastResponse>({
    queryKey: ["forecasts", storeId, itemId, horizon],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/forecasts", {
        params: { store_id: storeId, item_id: itemId, horizon },
      });
      return data;
    },
    enabled: Boolean(storeId && itemId),
  });
}

export function useForecastAccuracy(storeId?: string, itemId?: string, days = 30) {
  return useQuery<AccuracyResponse>({
    queryKey: ["forecast-accuracy", storeId, itemId, days],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/forecasts/accuracy", {
        params: { store_id: storeId, item_id: itemId, days },
      });
      return data;
    },
    enabled: Boolean(storeId && itemId),
  });
}
