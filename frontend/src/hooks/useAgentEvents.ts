import { useEffect, useRef, useState } from "react";
import type { AgentEvent } from "../types/api";
import { useAlertStore } from "../store/alertStore";
import { useAuthStore } from "../store/authStore";

const WS_BASE = import.meta.env.VITE_WS_BASE_URL ?? "ws://localhost:8000";
const RECONNECT_DELAY_MS = 3000;

export function useAgentEvents(onEvent?: (e: AgentEvent) => void) {
  const increment = useAlertStore((s) => s.increment);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const unmountedRef = useRef(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    unmountedRef.current = false;
    const token = useAuthStore.getState().token;
    if (!token) return;

    function connect() {
      if (unmountedRef.current) return;
      const url = `${WS_BASE}/ws/agent-events?token=${encodeURIComponent(token!)}`;
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (!unmountedRef.current) setConnected(true);
      };

      ws.onclose = () => {
        if (!unmountedRef.current) {
          setConnected(false);
          timerRef.current = setTimeout(connect, RECONNECT_DELAY_MS);
        }
      };

      ws.onerror = () => {
        // onclose fires after onerror — reconnect handled there
      };

      ws.onmessage = (msg) => {
        try {
          const event: AgentEvent = JSON.parse(msg.data);
          if (event.severity === "WARNING" || event.severity === "CRITICAL") {
            increment();
          }
          onEventRef.current?.(event);
        } catch {
          // ignore malformed messages
        }
      };
    }

    connect();

    return () => {
      unmountedRef.current = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      wsRef.current?.close();
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return { wsRef, connected };
}
