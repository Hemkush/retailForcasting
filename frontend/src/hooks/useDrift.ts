import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { DriftAlert } from "../types/api";

interface DriftAlertsParams {
  resolved?: boolean;   // false = unresolved only (default); true = all alerts
  storeId?: string;
  itemId?: string;
  severity?: "LOW" | "MEDIUM" | "HIGH";
}

export function useDriftAlerts(params: DriftAlertsParams = {}) {
  const { resolved = false, storeId, itemId, severity } = params;
  return useQuery<DriftAlert[]>({
    queryKey: ["drift-alerts", resolved, storeId, itemId, severity],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/drift/alerts", {
        params: {
          resolved,
          ...(storeId   && { store_id:  storeId   }),
          ...(itemId    && { item_id:   itemId    }),
          ...(severity  && { severity              }),
        },
      });
      return data;
    },
  });
}

export function useDriftReport(storeId: string) {
  return useQuery<{ store_id: string; report_url: string; note: string }>({
    queryKey: ["drift-report", storeId],
    queryFn: async () => {
      const { data } = await apiClient.get(`/api/v1/drift/report/${storeId}`);
      return data;
    },
    enabled: Boolean(storeId),
  });
}
