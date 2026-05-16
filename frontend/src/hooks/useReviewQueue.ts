import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../lib/axios";
import type { ReviewQueueItem } from "../types/api";

export function useReviewQueue() {
  return useQuery<ReviewQueueItem[]>({
    queryKey: ["review-queue"],
    queryFn: async () => {
      const { data } = await apiClient.get("/api/v1/review-queue");
      return data;
    },
  });
}

export function useApproveItem() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, notes }: { id: string; notes?: string }) => {
      const { data } = await apiClient.post(`/api/v1/review-queue/${id}/approve`, {
        notes,
      });
      return data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["review-queue"] }),
  });
}

export function useRejectItem() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, notes }: { id: string; notes?: string }) => {
      const { data } = await apiClient.post(`/api/v1/review-queue/${id}/reject`, {
        notes,
      });
      return data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["review-queue"] }),
  });
}
