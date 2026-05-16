import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { ModelRegistryEntry } from "../types/api";

export function useModelRegistry() {
  return useQuery<{ models: ModelRegistryEntry[] }>({
    queryKey: ["model-registry"],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/models/registry");
      return data;
    },
  });
}

export function useRollbackModel(modelName: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (reason: string) => {
      const { data } = await apiClient.post(`/api/v1/models/${modelName}/rollback`, {
        reason,
      });
      return data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["model-registry"] }),
  });
}
