import { create } from "zustand";

interface AlertState {
  alertCount: number;
  increment: () => void;
  reset: () => void;
}

export const useAlertStore = create<AlertState>((set) => ({
  alertCount: 0,
  increment: () => set((s) => ({ alertCount: s.alertCount + 1 })),
  reset: () => set({ alertCount: 0 }),
}));
