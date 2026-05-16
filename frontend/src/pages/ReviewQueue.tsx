import { useEffect, useState } from "react";
import { CheckCircle, Clock, XCircle } from "lucide-react";
import SlideOver from "../components/ui/SlideOver";
import { useApproveItem, useRejectItem, useReviewQueue } from "../hooks/useReviewQueue";
import type { ReviewQueueItem } from "../types/api";

const ESCALATION_REASONS: Record<string, { headline: string; why: string; risk: string; autonomyNote: string }> = {
  EXTERNAL_SHOCK: {
    headline: "Unexplained demand shock detected",
    why: "The model detected a sudden demand spike or drop that doesn't match any known pattern — seasonal shift, promotion, or historical precedent. The AI cannot classify the cause with confidence.",
    risk: "Retraining on shock data without understanding the cause could bake a one-time anomaly into the model, degrading future accuracy.",
    autonomyNote: "EXTERNAL_SHOCK always escalates to human review. The AI never retrains autonomously on unexplained signals.",
  },
  DATA_QUALITY: {
    headline: "Input data quality issue detected",
    why: "The monitoring pipeline found missing values, outlier counts, or distribution anomalies in the incoming sales data. Training on corrupted data produces worse models.",
    risk: "If approved without investigation, the retrained model may learn from noise rather than signal — causing silent accuracy degradation.",
    autonomyNote: "DATA_QUALITY halts all retraining until a PLANNER confirms the data source is reliable.",
  },
  GRADUAL_DRIFT: {
    headline: "Gradual distribution shift exceeds threshold",
    why: "PSI (Population Stability Index) crossed 0.2, indicating the current sales distribution has shifted meaningfully from what the model was trained on.",
    risk: "Ignored drift compounds over time — small errors accumulate until forecasts are significantly wrong.",
    autonomyNote: "For gradual drift the AI would normally retrain autonomously, but the circuit breaker or confidence threshold triggered escalation.",
  },
  SEASONALITY_SHIFT: {
    headline: "Seasonal pattern change detected",
    why: "Year-over-year seasonal patterns for this store or item have shifted — the model's seasonal features may no longer reflect actual demand cycles.",
    risk: "Approving retraining updates the seasonal weights to reflect current reality. Rejecting leaves the model using stale seasonal priors.",
    autonomyNote: "Escalated because the shift magnitude exceeded the autonomous retrain threshold.",
  },
};

const DEFAULT_ESCALATION = {
  headline: "Anomaly requires PLANNER review",
  why: "The monitoring agent detected an anomaly that does not fit a known autonomous resolution path.",
  risk: "Context-specific — review the agent recommendation and context data below.",
  autonomyNote: "This alert type routes to human review by policy.",
};

const ALERT_STYLES: Record<string, { color: string; bg: string; border: string }> = {
  EXTERNAL_SHOCK:   { color: "#F87171", bg: "rgba(239,68,68,0.06)",   border: "rgba(239,68,68,0.25)"   },
  GRADUAL_DRIFT:    { color: "#FBBF24", bg: "rgba(251,191,36,0.06)",  border: "rgba(251,191,36,0.25)"  },
  DATA_QUALITY:     { color: "#FB923C", bg: "rgba(251,146,60,0.06)",  border: "rgba(251,146,60,0.25)"  },
  SEASONALITY_SHIFT:{ color: "#C084FC", bg: "rgba(192,132,252,0.06)", border: "rgba(192,132,252,0.25)" },
};
const DEFAULT_ALERT_STYLE = { color: "#7090BC", bg: "rgba(112,144,188,0.06)", border: "rgba(112,144,188,0.25)" };

function formatDate(ts: string) {
  return new Date(ts).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function ContextTable({ context }: { context: Record<string, unknown> }) {
  const entries = Object.entries(context).filter(([, v]) => v !== null && v !== undefined);
  if (entries.length === 0) return null;
  return (
    <div style={{ marginTop: "12px", border: "1px solid #192D4A", borderRadius: "8px", overflow: "hidden" }}>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <tbody>
          {entries.map(([k, v]) => (
            <tr key={k} style={{ borderBottom: "1px solid #101E33" }}>
              <td style={{ padding: "7px 12px", background: "#0D1828", color: "#5470A0", fontSize: "11px", fontWeight: 600, width: "33%" }}>{k}</td>
              <td style={{ padding: "7px 12px", color: "#A0B8D8", fontFamily: "JetBrains Mono", fontSize: "11px" }}>{String(v)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const inputStyle = {
  border: "1px solid #192D4A",
  borderRadius: "8px",
  padding: "8px 12px",
  fontSize: "13px",
  background: "#0D1828",
  color: "#CDE0F2",
  fontFamily: "Outfit, sans-serif",
  width: "100%",
  resize: "none" as const,
  boxSizing: "border-box" as const,
};

export default function ReviewQueue() {
  const { data = [], isLoading } = useReviewQueue();
  const approve = useApproveItem();
  const reject  = useRejectItem();

  const [selected, setSelected] = useState<ReviewQueueItem | null>(null);
  const [notes,    setNotes]    = useState("");
  const [action,   setAction]   = useState<"approve" | "reject" | null>(null);
  const [submitted, setSubmitted] = useState<"approve" | "reject" | null>(null);

  const pending = data.filter((item) => item.status === "PENDING");

  // Close and reset after success — more reliable than inline onSuccess in TanStack v5
  useEffect(() => {
    if (approve.isSuccess || reject.isSuccess) {
      setSubmitted(action);
      const timer = setTimeout(() => {
        setSelected(null);
        setNotes("");
        setAction(null);
        setSubmitted(null);
        approve.reset();
        reject.reset();
      }, 3000);
      return () => clearTimeout(timer);
    }
  }, [approve.isSuccess, reject.isSuccess]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleAction = () => {
    if (!selected || !action) return;
    if (action === "approve") approve.mutate({ id: selected.id, notes });
    else reject.mutate({ id: selected.id, notes });
  };

  const isBusy = approve.isPending || reject.isPending;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
            Human Review Queue
          </h1>
          <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
            Decisions requiring PLANNER approval before retraining proceeds
          </p>
        </div>
        {pending.length > 0 && (
          <span
            className="flex items-center gap-2 shrink-0 px-3 py-1.5 rounded-full text-sm font-medium"
            style={{ background: "rgba(251,191,36,0.1)", border: "1px solid rgba(251,191,36,0.25)", color: "#FCD34D" }}
          >
            <Clock size={14} />
            {pending.length} pending
          </span>
        )}
      </div>

      {/* ── Items ──────────────────────────────────────────────────────────── */}
      {isLoading ? (
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {[...Array(3)].map((_, i) => (
            <div key={i} style={{ height: "120px", borderRadius: "12px", background: "#0A1221", border: "1px solid #192D4A", animation: "pulse 1.5s ease-in-out infinite" }} />
          ))}
        </div>
      ) : pending.length === 0 ? (
        <div
          className="flex flex-col items-center justify-center rounded-xl py-16"
          style={{ background: "#0A1221", border: "1px solid #192D4A" }}
        >
          <CheckCircle size={40} style={{ color: "#34D399", marginBottom: "12px", filter: "drop-shadow(0 0 8px rgba(52,211,153,0.5))" }} />
          <p style={{ color: "#CDE0F2", fontWeight: 600, fontSize: "15px" }}>All caught up</p>
          <p style={{ color: "#3D5888", fontSize: "13px", marginTop: "4px" }}>No pending review items at this time.</p>
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {pending.map((item) => {
            const style = ALERT_STYLES[item.alert_type] ?? DEFAULT_ALERT_STYLE;
            return (
              <div
                key={item.id}
                className="rounded-xl p-5"
                style={{
                  background: style.bg,
                  border: `1px solid ${style.border}`,
                  borderLeft: `3px solid ${style.color}`,
                }}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-2">
                      <span
                        style={{
                          fontSize: "11px", fontWeight: 700, padding: "2px 8px", borderRadius: "6px",
                          color: style.color, background: "rgba(0,0,0,0.3)", letterSpacing: "0.04em",
                        }}
                      >
                        {item.alert_type}
                      </span>
                      <span style={{ fontSize: "11px", color: "#3D5888", fontFamily: "JetBrains Mono" }}>
                        {formatDate(item.created_at)}
                      </span>
                    </div>
                    <p style={{ fontSize: "13px", color: "#A0B8D8", lineHeight: 1.6 }}>
                      {item.agent_recommendation}
                    </p>
                    {item.context && Object.keys(item.context).length > 0 && (
                      <details style={{ marginTop: "8px" }}>
                        <summary style={{ fontSize: "12px", color: "#38BDF8", cursor: "pointer" }}>
                          Show context ›
                        </summary>
                        <ContextTable context={item.context} />
                      </details>
                    )}
                  </div>
                  <button
                    onClick={() => { setSelected(item); setNotes(""); setAction(null); }}
                    style={{
                      shrink: 0,
                      fontSize: "13px", fontWeight: 600, padding: "6px 14px", borderRadius: "8px",
                      background: "rgba(56,189,248,0.08)", border: "1px solid rgba(56,189,248,0.2)",
                      color: "#38BDF8", cursor: "pointer", whiteSpace: "nowrap",
                    }}
                    onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.background = "rgba(56,189,248,0.15)")}
                    onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.background = "rgba(56,189,248,0.08)")}
                  >
                    Review →
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ── Review SlideOver ───────────────────────────────────────────────── */}
      <SlideOver
        open={Boolean(selected)}
        onClose={() => { setSelected(null); setNotes(""); setAction(null); }}
        title="Review Agent Decision"
      >
        {selected && (
          <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
            {/* Alert type */}
            <div>
              <p className="section-label mb-2">Alert Type</p>
              <span
                style={{
                  display: "inline-flex", alignItems: "center", padding: "4px 12px",
                  borderRadius: "8px", fontSize: "13px", fontWeight: 700,
                  color: (ALERT_STYLES[selected.alert_type] ?? DEFAULT_ALERT_STYLE).color,
                  background: (ALERT_STYLES[selected.alert_type] ?? DEFAULT_ALERT_STYLE).bg,
                  border: `1px solid ${(ALERT_STYLES[selected.alert_type] ?? DEFAULT_ALERT_STYLE).border}`,
                }}
              >
                {selected.alert_type}
              </span>
            </div>

            {/* Why human review */}
            {(() => {
              const er = ESCALATION_REASONS[selected.alert_type] ?? DEFAULT_ESCALATION;
              return (
                <div style={{ background: "rgba(251,191,36,0.04)", border: "1px solid rgba(251,191,36,0.18)", borderRadius: "10px", padding: "14px 16px" }}>
                  <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.08em", color: "#FCD34D", textTransform: "uppercase", marginBottom: "10px" }}>
                    Why does this require human review?
                  </p>
                  <p style={{ fontSize: "13px", fontWeight: 600, color: "#CDE0F2", marginBottom: "6px" }}>{er.headline}</p>
                  <p style={{ fontSize: "12px", color: "#7090BC", lineHeight: 1.6, marginBottom: "10px" }}>{er.why}</p>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
                    <div style={{ background: "rgba(239,68,68,0.06)", border: "1px solid rgba(239,68,68,0.15)", borderRadius: "8px", padding: "10px 12px" }}>
                      <p style={{ fontSize: "10px", fontWeight: 700, color: "#F87171", letterSpacing: "0.07em", textTransform: "uppercase", marginBottom: "4px" }}>Risk if mishandled</p>
                      <p style={{ fontSize: "11px", color: "#7090BC", lineHeight: 1.5 }}>{er.risk}</p>
                    </div>
                    <div style={{ background: "rgba(52,211,153,0.05)", border: "1px solid rgba(52,211,153,0.15)", borderRadius: "8px", padding: "10px 12px" }}>
                      <p style={{ fontSize: "10px", fontWeight: 700, color: "#34D399", letterSpacing: "0.07em", textTransform: "uppercase", marginBottom: "4px" }}>AI autonomy rule</p>
                      <p style={{ fontSize: "11px", color: "#7090BC", lineHeight: 1.5 }}>{er.autonomyNote}</p>
                    </div>
                  </div>
                </div>
              );
            })()}

            {/* Recommendation */}
            <div>
              <p className="section-label mb-2">Agent Recommendation</p>
              <p
                style={{
                  fontSize: "13px", color: "#A0B8D8", lineHeight: 1.7,
                  background: "#0D1828", borderRadius: "8px", padding: "12px",
                  border: "1px solid #192D4A",
                }}
              >
                {selected.agent_recommendation}
              </p>
            </div>

            {/* Context */}
            {selected.context && Object.keys(selected.context).length > 0 && (
              <div>
                <p className="section-label mb-1">Context</p>
                <ContextTable context={selected.context} />
              </div>
            )}

            {/* Notes */}
            <div>
              <label className="section-label mb-2 block">Reviewer Notes</label>
              <textarea
                style={inputStyle}
                rows={3}
                placeholder="Add notes for the audit trail (optional)…"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            {/* Action buttons */}
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => setAction("approve")}
                style={{
                  display: "flex", alignItems: "center", justifyContent: "center", gap: "8px",
                  padding: "10px", borderRadius: "8px", fontSize: "13px", fontWeight: 600,
                  cursor: "pointer", transition: "all 0.15s",
                  background: action === "approve" ? "#059669" : "rgba(52,211,153,0.08)",
                  border: `1px solid ${action === "approve" ? "#059669" : "rgba(52,211,153,0.25)"}`,
                  color: action === "approve" ? "white" : "#6EE7B7",
                  boxShadow: action === "approve" ? "0 0 16px rgba(52,211,153,0.3)" : "none",
                }}
              >
                <CheckCircle size={15} />
                Approve
              </button>
              <button
                onClick={() => setAction("reject")}
                style={{
                  display: "flex", alignItems: "center", justifyContent: "center", gap: "8px",
                  padding: "10px", borderRadius: "8px", fontSize: "13px", fontWeight: 600,
                  cursor: "pointer", transition: "all 0.15s",
                  background: action === "reject" ? "#DC2626" : "rgba(239,68,68,0.08)",
                  border: `1px solid ${action === "reject" ? "#DC2626" : "rgba(239,68,68,0.25)"}`,
                  color: action === "reject" ? "white" : "#FCA5A5",
                  boxShadow: action === "reject" ? "0 0 16px rgba(239,68,68,0.3)" : "none",
                }}
              >
                <XCircle size={15} />
                Reject
              </button>
            </div>

            {/* Confirm / Success */}
            {submitted ? (
              <div style={{ borderTop: "1px solid #101E33", paddingTop: "16px" }}>
                {submitted === "approve" ? (
                  <div style={{ background: "rgba(52,211,153,0.06)", border: "1px solid rgba(52,211,153,0.2)", borderRadius: "10px", padding: "14px 16px" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                      <CheckCircle size={16} style={{ color: "#34D399", flexShrink: 0 }} />
                      <p style={{ fontSize: "13px", fontWeight: 600, color: "#6EE7B7" }}>Approved — recorded in audit trail</p>
                    </div>
                    <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.6 }}>
                      TrainingNode is running in the background. Watch the{" "}
                      <span style={{ color: "#38BDF8" }}>Agent Activity</span> feed for
                      RETRAINING_STARTED and MODEL_PROMOTED events.
                    </p>
                    <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "6px" }}>Closing in 3 seconds…</p>
                  </div>
                ) : (
                  <div style={{ background: "rgba(239,68,68,0.06)", border: "1px solid rgba(239,68,68,0.2)", borderRadius: "10px", padding: "14px 16px" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "4px" }}>
                      <XCircle size={16} style={{ color: "#F87171", flexShrink: 0 }} />
                      <p style={{ fontSize: "13px", fontWeight: 600, color: "#FCA5A5" }}>Rejected — no model change</p>
                    </div>
                    <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "6px" }}>Closing in 3 seconds…</p>
                  </div>
                )}
              </div>
            ) : action && (
              <div style={{ borderTop: "1px solid #101E33", paddingTop: "16px" }}>
                <p style={{ fontSize: "12px", color: "#5470A0", marginBottom: "12px" }}>
                  {action === "approve"
                    ? "Approving will schedule training in the background. This cannot be undone."
                    : "Rejecting closes this item with no model change."}
                </p>
                <button
                  onClick={handleAction}
                  disabled={isBusy}
                  style={{
                    width: "100%", padding: "10px", borderRadius: "8px", border: "none",
                    cursor: isBusy ? "not-allowed" : "pointer",
                    background: action === "approve" ? "#059669" : "#DC2626",
                    color: "white", fontSize: "14px", fontWeight: 600, fontFamily: "Outfit, sans-serif",
                    opacity: isBusy ? 0.7 : 1,
                    boxShadow: action === "approve" ? "0 0 16px rgba(52,211,153,0.25)" : "0 0 16px rgba(239,68,68,0.25)",
                  }}
                >
                  {isBusy ? (
                    <span style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: "8px" }}>
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" style={{ animation: "spin 1s linear infinite" }}>
                        <circle cx="12" cy="12" r="10" stroke="rgba(255,255,255,0.3)" strokeWidth="3" />
                        <path d="M12 2a10 10 0 0 1 10 10" stroke="white" strokeWidth="3" strokeLinecap="round" />
                      </svg>
                      Submitting…
                    </span>
                  ) : `Confirm ${action === "approve" ? "Approval" : "Rejection"} →`}
                </button>
              </div>
            )}
          </div>
        )}
      </SlideOver>
    </div>
  );
}
