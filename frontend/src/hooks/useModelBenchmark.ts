import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { ModelBenchmarkResponse } from "../types/api";

export function useModelBenchmark() {
  return useQuery<ModelBenchmarkResponse>({
    queryKey: ["model-benchmark"],
    queryFn: () =>
      apiClient.get<ModelBenchmarkResponse>("/api/v1/models/benchmark").then((r) => r.data),
    staleTime: 120_000,
  });
}
