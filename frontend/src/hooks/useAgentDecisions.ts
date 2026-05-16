import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { AgentDecision, CircuitBreakerState, PaginatedResponse } from "../types/api";

export function useAgentDecisions(page = 1, pageSize = 20) {
  return useQuery<PaginatedResponse<AgentDecision>>({
    queryKey: ["agent-decisions", page, pageSize],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/agents/decisions", {
        params: { page, page_size: pageSize },
      });
      return data;
    },
  });
}

export function useCircuitBreaker() {
  return useQuery<CircuitBreakerState>({
    queryKey: ["circuit-breaker"],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/agents/circuit-breaker");
      return data;
    },
    refetchInterval: 30_000,
  });
}

export function useResetCircuitBreaker() {
  const qc = useQueryClient();
  return useMutation<{ status: string; message: string }, Error>({
    mutationFn: async () => {
      const { data } = await apiClient.post("/api/v1/agents/circuit-breaker/reset");
      return data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["circuit-breaker"] }),
  });
}
