import { useState } from "react";
import Badge from "../components/ui/Badge";
import AgentPipelineView from "../components/agents/AgentPipelineView";
import { useAgentDecisions, useCircuitBreaker, useResetCircuitBreaker } from "../hooks/useAgentDecisions";
import { useAgentEvents } from "../hooks/useAgentEvents";
import { useAuthStore } from "../store/authStore";
import type { AgentDecision, AgentEvent } from "../types/api";
import { apiClient } from "../lib/axios";

const NODE_STYLES: Record<string, { color: string; bg: string; border: string }> = {
  MonitoringNode: { color: "#38BDF8", bg: "rgba(56,189,248,0.08)",  border: "rgba(56,189,248,0.2)"  },
  DiagnosisNode:  { color: "#A5B4FC", bg: "rgba(129,140,248,0.08)", border: "rgba(129,140,248,0.2)" },
  DecisionNode:   { color: "#FCD34D", bg: "rgba(251,191,36,0.08)",  border: "rgba(251,191,36,0.2)"  },
  TrainingNode:   { color: "#6EE7B7", bg: "rgba(52,211,153,0.08)",  border: "rgba(52,211,153,0.2)"  },
  EvaluationNode: { color: "#67E8F9", bg: "rgba(56,189,248,0.08)",  border: "rgba(56,189,248,0.15)" },
};

const OUTCOME_SEVERITY: Record<string, "LOW" | "MEDIUM" | "HIGH"> = {
  COMPLETED: "LOW",
  APPROVED:  "LOW",
  PENDING:   "MEDIUM",
  REJECTED:  "HIGH",
};

function fmtTs(ts: string) {
  return new Date(ts).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function mapeCell(before?: number | null, after?: number | null) {
  if (before == null) return <span style={{ color: "#3D5888" }}>—</span>;
  const b = `${(before * 100).toFixed(2)}%`;
  if (after == null) return <span style={{ color: "#7090BC" }}>{b}</span>;
  const improved = after < before;
  return (
    <span style={{ fontFamily: "JetBrains Mono, monospace", fontSize: "12px" }}>
      <span style={{ color: "#7090BC" }}>{b}</span>
      <span style={{ color: improved ? "#34D399" : "#F87171", marginLeft: "6px" }}>
        → {(after * 100).toFixed(2)}%
      </span>
    </span>
  );
}

export default function Agents() {
  const role       = useAuthStore((s) => s.user?.role);
  const [page, setPage] = useState(1);
  const PAGE_SIZE  = 20;
  const { data, isLoading } = useAgentDecisions(page, PAGE_SIZE);
  const decisions: AgentDecision[] = data?.items ?? [];
  const total      = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const { data: cb } = useCircuitBreaker();
  const resetCb = useResetCircuitBreaker();

  const [events, setEvents] = useState<AgentEvent[]>([]);
  const { connected: wsConnected } = useAgentEvents((e) =>
    setEvents((prev) => [e, ...prev].slice(0, 60))
  );

  const [simulating, setSimulating] = useState(false);
  async function triggerSimulate() {
    setSimulating(true);
    try {
      await apiClient.post("/api/v1/agents/simulate");
    } finally {
      setTimeout(() => setSimulating(false), 14000); // sequence takes ~12s
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Title ──────────────────────────────────────────────────────────── */}
      <div>
        <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
          Agent Activity
        </h1>
        <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
          Real-time decision pipeline &amp; audit trail
        </p>
      </div>

      {/* ── Pipeline visualizer ─────────────────────────────────────────────── */}
      <AgentPipelineView events={events} />

      {/* ── AI Transparency ────────────────────────────────────────────────── */}
      <details open style={{ background: "#0A1221", border: "1px solid #192D4A", borderRadius: "12px", overflow: "hidden" }}>
        <summary
          style={{
            padding: "14px 20px",
            borderBottom: "1px solid #101E33",
            cursor: "pointer",
            listStyle: "none",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <span style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <svg width="15" height="15" viewBox="0 0 20 20" fill="none">
              <circle cx="10" cy="10" r="8.5" stroke="#A5B4FC" strokeWidth="1.5" />
              <path d="M10 9v5M10 7h.01" stroke="#A5B4FC" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
            <span style={{ fontSize: "12px", fontWeight: 700, letterSpacing: "0.08em", textTransform: "uppercase", color: "#A5B4FC" }}>
              AI Autonomy &amp; Transparency
            </span>
          </span>
          <span style={{ fontSize: "11px", color: "#3D5888" }}>What the AI controls — and what humans always decide</span>
        </summary>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "1px", background: "#101E33" }}>
          {/* Autonomous */}
          <div style={{ padding: "16px 20px", background: "#0A1221" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.08em", color: "#34D399", textTransform: "uppercase", marginBottom: "10px" }}>
              Autonomous (no approval needed)
            </p>
            {[
              { node: "MonitoringNode", desc: "Checks MAPE and PSI drift every 60 min against thresholds" },
              { node: "DiagnosisNode",  desc: "Classifies root cause using GPT-4o-mini with audit trail" },
              { node: "DecisionNode",   desc: "Selects action: retrain, wait, or escalate to human queue" },
              { node: "TrainingNode",   desc: "Retrains model on updated data when root cause is known" },
              { node: "EvaluationNode", desc: "Promotes challenger only if MAPE improves ≥ 2% and coverage ≥ 78%" },
            ].map(({ node, desc }) => (
              <div key={node} style={{ marginBottom: "10px" }}>
                <span style={{
                  display: "inline-block", fontSize: "10px", fontWeight: 700, fontFamily: "JetBrains Mono, monospace",
                  padding: "1px 6px", borderRadius: "4px", marginBottom: "3px",
                  background: "rgba(52,211,153,0.08)", border: "1px solid rgba(52,211,153,0.2)", color: "#34D399",
                }}>
                  {node}
                </span>
                <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.5 }}>{desc}</p>
              </div>
            ))}
          </div>

          {/* Human required */}
          <div style={{ padding: "16px 20px", background: "#0A1221" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.08em", color: "#F87171", textTransform: "uppercase", marginBottom: "10px" }}>
              Human Required (always)
            </p>
            {[
              { cause: "EXTERNAL_SHOCK",    desc: "Sudden unexplained demand spike or drop — AI cannot safely determine cause; planner local knowledge needed" },
              { cause: "DATA_QUALITY",      desc: "Missing, corrupt, or anomalous input data — retraining on bad data is never safe; halt until resolved" },
              { cause: "Circuit Breaker",   desc: "After 3 consecutive failed promotions the system halts and routes all decisions to this queue until a PLANNER resets it" },
            ].map(({ cause, desc }) => (
              <div key={cause} style={{ marginBottom: "10px" }}>
                <span style={{
                  display: "inline-block", fontSize: "10px", fontWeight: 700, fontFamily: "JetBrains Mono, monospace",
                  padding: "1px 6px", borderRadius: "4px", marginBottom: "3px",
                  background: "rgba(239,68,68,0.08)", border: "1px solid rgba(239,68,68,0.2)", color: "#F87171",
                }}>
                  {cause}
                </span>
                <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.5 }}>{desc}</p>
              </div>
            ))}
          </div>

          {/* Guardrails */}
          <div style={{ padding: "16px 20px", background: "#0A1221" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.08em", color: "#FCD34D", textTransform: "uppercase", marginBottom: "10px" }}>
              Guardrails
            </p>
            {[
              { label: "LLM fallback",       desc: "If GPT-4o-mini is unreachable, the agent falls back to rule-based heuristics — no decision is dropped" },
              { label: "Retry + backoff",     desc: "All OpenAI calls use 3-attempt exponential backoff before falling back — transient outages are absorbed" },
              { label: "Audit trail",         desc: "Every node decision, root cause, token count, and MAPE delta is logged permanently in agent_decisions — nothing is deleted" },
              { label: "No silent promotion", desc: "A challenger model can only become champion through EvaluationNode with documented MAPE evidence; rollback is always available" },
              { label: "Data privacy",        desc: "M5 dataset contains no PII — all store and item identifiers are anonymised codes (CA_1, FOODS_1_001)" },
            ].map(({ label, desc }) => (
              <div key={label} style={{ marginBottom: "10px" }}>
                <span style={{
                  display: "inline-block", fontSize: "10px", fontWeight: 700, fontFamily: "JetBrains Mono, monospace",
                  padding: "1px 6px", borderRadius: "4px", marginBottom: "3px",
                  background: "rgba(251,191,36,0.08)", border: "1px solid rgba(251,191,36,0.2)", color: "#FCD34D",
                }}>
                  {label}
                </span>
                <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.5 }}>{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </details>

      {/* ── Circuit breaker ─────────────────────────────────────────────────── */}
      {cb && (
        <div
          className="flex items-center justify-between rounded-xl px-5 py-3"
          style={{
            background: cb.is_open ? "rgba(239,68,68,0.06)" : "rgba(52,211,153,0.06)",
            border: `1px solid ${cb.is_open ? "rgba(239,68,68,0.25)" : "rgba(52,211,153,0.2)"}`,
          }}
        >
          <div className="flex items-center gap-3">
            <span
              style={{
                width: "8px",
                height: "8px",
                borderRadius: "50%",
                background: cb.is_open ? "#EF4444" : "#34D399",
                boxShadow: cb.is_open ? "0 0 10px rgba(239,68,68,0.7)" : "0 0 10px rgba(52,211,153,0.7)",
                display: "inline-block",
              }}
            />
            <div>
              <p style={{ fontSize: "13px", fontWeight: 600, color: cb.is_open ? "#FCA5A5" : "#6EE7B7" }}>
                Circuit Breaker: {cb.is_open ? "OPEN — autonomous retraining halted" : "Closed"}
              </p>
              <p style={{ fontSize: "11px", color: "#5470A0", marginTop: "2px" }}>
                {cb.consecutive_failures} consecutive failure{cb.consecutive_failures !== 1 ? "s" : ""}
                {cb.is_open && " · All decisions routed to human review"}
              </p>
            </div>
          </div>
          {cb.is_open && role === "PLANNER" && (
            <button
              onClick={() => resetCb.mutate()}
              disabled={resetCb.isPending}
              style={{
                fontSize: "12px",
                fontWeight: 600,
                color: "white",
                background: "#DC2626",
                border: "none",
                borderRadius: "8px",
                padding: "6px 14px",
                cursor: "pointer",
                opacity: resetCb.isPending ? 0.5 : 1,
              }}
            >
              {resetCb.isPending ? "Resetting…" : "Reset"}
            </button>
          )}
        </div>
      )}

      {/* ── Live event stream ───────────────────────────────────────────────── */}
      <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
        <div
          className="flex items-center justify-between px-5 py-4"
          style={{ borderBottom: "1px solid #101E33" }}
        >
          <p className="section-label">Live Event Stream</p>
          <div className="flex items-center gap-3">
            <button
              onClick={triggerSimulate}
              disabled={simulating || !wsConnected}
              style={{
                fontSize: "11px",
                fontWeight: 600,
                color: simulating ? "#5470A0" : "#A5B4FC",
                background: simulating ? "rgba(100,100,150,0.06)" : "rgba(165,180,252,0.08)",
                border: `1px solid ${simulating ? "rgba(100,100,150,0.15)" : "rgba(165,180,252,0.2)"}`,
                borderRadius: "6px",
                padding: "4px 10px",
                cursor: simulating || !wsConnected ? "not-allowed" : "pointer",
                letterSpacing: "0.04em",
                transition: "all 0.15s",
              }}
            >
              {simulating ? "Simulating…" : "▶ Simulate Run"}
            </button>
            <span className="flex items-center gap-2 text-xs" style={{ color: wsConnected ? "#34D399" : "#5470A0" }}>
              <span
                style={{
                  display: "inline-block", width: "6px", height: "6px", borderRadius: "50%",
                  background: wsConnected ? "#34D399" : "#3D5888",
                  boxShadow: wsConnected ? "0 0 6px rgba(52,211,153,0.8)" : "none",
                  animation: wsConnected ? "pulse 2s infinite" : "none",
                }}
              />
              {wsConnected ? "Connected" : "Connecting…"}
            </span>
          </div>
        </div>

        {events.length === 0 ? (
          <div className="flex items-center justify-center py-10">
            <p style={{ color: "#3D5888", fontSize: "13px" }}>
              No events yet — agent activity will appear here in real time.
            </p>
          </div>
        ) : (
          <div style={{ maxHeight: "220px", overflowY: "auto", padding: "4px 0" }}>
            {events.map((e, i) => (
              <div
                key={i}
                className="flex items-start gap-3 px-5 py-2.5 transition-colors"
                style={{ borderBottom: "1px solid #0D1828" }}
                onMouseEnter={(el) => ((el.currentTarget as HTMLDivElement).style.background = "rgba(56,189,248,0.03)")}
                onMouseLeave={(el) => ((el.currentTarget as HTMLDivElement).style.background = "transparent")}
              >
                <Badge severity={e.severity} />
                <div className="flex-1 min-w-0">
                  <p style={{ fontSize: "13px", color: "#A0B8D8" }}>{e.message}</p>
                  <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "2px", fontFamily: "JetBrains Mono" }}>
                    {e.event_type} ·{" "}
                    {new Date(e.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ── Decision audit log ─────────────────────────────────────────────── */}
      <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
        <div
          className="flex items-center justify-between px-5 py-4"
          style={{ borderBottom: "1px solid #101E33" }}
        >
          <p className="section-label">Decision Audit Log</p>
          <span style={{ fontSize: "11px", color: "#3D5888", fontFamily: "JetBrains Mono" }}>
            {total.toLocaleString()} decisions
          </span>
        </div>

        {isLoading ? (
          <div style={{ padding: "20px", display: "flex", flexDirection: "column", gap: "8px" }}>
            {[...Array(5)].map((_, i) => (
              <div
                key={i}
                style={{ height: "40px", borderRadius: "8px", background: "#0D1828", animation: "pulse 1.5s ease-in-out infinite" }}
              />
            ))}
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="table-dark" style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  {["Time", "Node", "Root Cause", "Decision", "Outcome", "MAPE Before → After", "Tokens"].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {decisions.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ padding: "40px", textAlign: "center", color: "#3D5888", fontSize: "13px" }}>
                      No decisions recorded yet.
                    </td>
                  </tr>
                ) : (
                  decisions.map((d: AgentDecision) => {
                    const ns = NODE_STYLES[d.node] ?? { color: "#A0B8D8", bg: "rgba(160,184,216,0.08)", border: "rgba(160,184,216,0.2)" };
                    return (
                      <tr key={d.id}>
                        <td className="td-mono" style={{ whiteSpace: "nowrap", color: "#5470A0" }}>
                          {fmtTs(d.timestamp)}
                        </td>
                        <td>
                          <span
                            style={{
                              display: "inline-flex", alignItems: "center", padding: "2px 8px",
                              borderRadius: "6px", fontSize: "11px", fontWeight: 600,
                              color: ns.color, background: ns.bg, border: `1px solid ${ns.border}`,
                            }}
                          >
                            {d.node}
                          </span>
                        </td>
                        <td style={{ color: "#7090BC", fontSize: "12px" }}>
                          {d.root_cause ?? <span style={{ color: "#213557" }}>—</span>}
                        </td>
                        <td className="td-primary" style={{ fontSize: "12px" }}>{d.decision}</td>
                        <td>
                          <Badge severity={OUTCOME_SEVERITY[d.outcome] ?? "MEDIUM"} label={d.outcome} />
                        </td>
                        <td>{mapeCell(d.mape_before, d.mape_after)}</td>
                        <td className="td-mono" style={{ color: "#3D5888" }}>
                          {d.openai_tokens_used?.toLocaleString() ?? "—"}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div
            className="flex items-center justify-between px-5 py-4"
            style={{ borderTop: "1px solid #101E33" }}
          >
            <button
              disabled={page === 1}
              onClick={() => setPage((p) => p - 1)}
              style={{
                fontSize: "13px",
                fontWeight: 500,
                background: "transparent",
                border: "none",
                cursor: page === 1 ? "not-allowed" : "pointer",
                color: page === 1 ? "#213557" : "#38BDF8",
              }}
            >
              ← Previous
            </button>
            <span style={{ fontSize: "12px", color: "#5470A0", fontFamily: "JetBrains Mono" }}>
              {page} / {totalPages}
            </span>
            <button
              disabled={page === totalPages}
              onClick={() => setPage((p) => p + 1)}
              style={{
                fontSize: "13px",
                fontWeight: 500,
                background: "transparent",
                border: "none",
                cursor: page === totalPages ? "not-allowed" : "pointer",
                color: page === totalPages ? "#213557" : "#38BDF8",
              }}
            >
              Next →
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
