import { useState, useEffect } from "react";
import { Activity, Brain, GitBranch, Cpu, CheckCircle2 } from "lucide-react";
import type { AgentEvent } from "../../types/api";

interface PipelineNode {
  id: string;
  label: string;
  usesAI: boolean;
  aiModel?: string;
  eventTypes: string[];
  description: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  Icon: any;
  color: string;
}

const NODES: PipelineNode[] = [
  {
    id: "MonitoringNode",
    label: "Monitoring",
    usesAI: false,
    eventTypes: ["DRIFT_DETECTED", "NO_DRIFT", "CIRCUIT_BREAKER_OPEN"],
    description: "Computes rolling MAPE & PSI drift score on recent actuals",
    Icon: Activity,
    color: "#38BDF8",
  },
  {
    id: "DiagnosisNode",
    label: "Diagnosis",
    usesAI: true,
    aiModel: "gpt-4o-mini",
    eventTypes: ["DIAGNOSIS_COMPLETE"],
    description: "Classifies root cause of forecast degradation via OpenAI",
    Icon: Brain,
    color: "#A5B4FC",
  },
  {
    id: "DecisionNode",
    label: "Decision",
    usesAI: true,
    aiModel: "gpt-4o-mini",
    eventTypes: ["DECISION_MADE", "HUMAN_REVIEW_REQUIRED"],
    description: "Selects retraining action & generates rationale via OpenAI",
    Icon: GitBranch,
    color: "#FCD34D",
  },
  {
    id: "TrainingNode",
    label: "Training",
    usesAI: false,
    eventTypes: ["RETRAINING_STARTED"],
    description: "Retrains LightGBM in shadow mode with updated feature data",
    Icon: Cpu,
    color: "#6EE7B7",
  },
  {
    id: "EvaluationNode",
    label: "Evaluation",
    usesAI: false,
    eventTypes: ["MODEL_PROMOTED"],
    description: "Promotes challenger if MAPE improves ≥ 2% over champion",
    Icon: CheckCircle2,
    color: "#67E8F9",
  },
];

interface NodeState {
  lastEvent: AgentEvent;
  activeUntil: number;
}

interface Props {
  events: AgentEvent[];
}

export default function AgentPipelineView({ events }: Props) {
  const [nodeStates, setNodeStates] = useState<Record<string, NodeState>>({});
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const latest = events[0];
    if (!latest) return;
    const matchingNode = NODES.find((n) => n.eventTypes.includes(latest.event_type));
    if (!matchingNode) return;
    setNodeStates((prev) => ({
      ...prev,
      [matchingNode.id]: { lastEvent: latest, activeUntil: Date.now() + 30_000 },
    }));
  }, [events]);

  const activeCount = Object.values(nodeStates).filter((s) => now < s.activeUntil).length;

  return (
    <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>

      {/* Header */}
      <div className="flex items-start justify-between mb-5">
        <div>
          <p className="section-label mb-1">Agent Pipeline</p>
          <p style={{ fontSize: "11px", color: "#3D5888" }}>
            Autonomous loop · runs every 60 min via Prefect · 5 nodes · 2 call OpenAI
          </p>
        </div>
        {activeCount > 0 && (
          <span
            className="flex items-center gap-2"
            style={{
              fontSize: "11px",
              fontWeight: 600,
              color: "#34D399",
              background: "rgba(52,211,153,0.08)",
              border: "1px solid rgba(52,211,153,0.2)",
              borderRadius: "20px",
              padding: "4px 10px",
            }}
          >
            <span
              style={{
                width: "6px",
                height: "6px",
                borderRadius: "50%",
                background: "#34D399",
                boxShadow: "0 0 8px rgba(52,211,153,0.8)",
                display: "inline-block",
                animation: "pulse 1.5s ease-in-out infinite",
              }}
            />
            Running
          </span>
        )}
      </div>

      {/* Pipeline row */}
      <div style={{ display: "flex", alignItems: "stretch", gap: "0", overflowX: "auto", paddingBottom: "2px" }}>
        {NODES.map((node, i) => {
          const state = nodeStates[node.id];
          const isActive = state ? now < state.activeUntil : false;
          const hasRun = Boolean(state);
          const { Icon } = node;

          return (
            <div key={node.id} style={{ display: "flex", alignItems: "stretch", flex: 1, minWidth: "120px" }}>

              {/* Arrow connector */}
              {i > 0 && (
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    padding: "0 4px",
                    flexShrink: 0,
                    color: "#192D4A",
                  }}
                >
                  <svg width="18" height="12" viewBox="0 0 18 12" fill="none">
                    <path
                      d="M0 6H14M10 2L18 6L10 10"
                      stroke={hasRun ? "#2A4A6E" : "#192D4A"}
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </div>
              )}

              {/* Node card */}
              <div
                style={{
                  flex: 1,
                  borderRadius: "10px",
                  padding: "12px 10px",
                  border: `1px solid ${isActive ? node.color + "50" : hasRun ? "#1E3A5F" : "#192D4A"}`,
                  background: isActive ? `${node.color}0A` : hasRun ? "#0D1828" : "#080F1B",
                  transition: "all 0.4s ease",
                  boxShadow: isActive ? `0 0 20px ${node.color}20` : "none",
                  position: "relative",
                  overflow: "hidden",
                }}
              >
                {/* Radial glow when active */}
                {isActive && (
                  <div
                    style={{
                      position: "absolute",
                      inset: 0,
                      background: `radial-gradient(ellipse at 50% -20%, ${node.color}18 0%, transparent 70%)`,
                      pointerEvents: "none",
                    }}
                  />
                )}

                {/* Active pulse dot */}
                {isActive && (
                  <div
                    style={{
                      position: "absolute",
                      top: "8px",
                      right: "8px",
                      width: "6px",
                      height: "6px",
                      borderRadius: "50%",
                      background: node.color,
                      boxShadow: `0 0 8px ${node.color}`,
                      animation: "pulse 1.5s ease-in-out infinite",
                    }}
                  />
                )}

                {/* Icon + AI badge */}
                <div className="flex items-center justify-between mb-2">
                  <div
                    style={{
                      width: "26px",
                      height: "26px",
                      borderRadius: "7px",
                      background: `${node.color}18`,
                      border: `1px solid ${node.color}30`,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                    }}
                  >
                    <Icon size={12} style={{ color: isActive ? node.color : node.color + "99" }} />
                  </div>
                  {node.usesAI && (
                    <span
                      title={`Calls OpenAI ${node.aiModel}`}
                      style={{
                        fontSize: "8px",
                        fontWeight: 700,
                        padding: "2px 5px",
                        borderRadius: "4px",
                        background: "rgba(129,140,248,0.15)",
                        border: "1px solid rgba(129,140,248,0.3)",
                        color: "#A5B4FC",
                        letterSpacing: "0.04em",
                        cursor: "default",
                        flexShrink: 0,
                      }}
                    >
                      AI
                    </span>
                  )}
                </div>

                {/* Label */}
                <p
                  style={{
                    fontSize: "11px",
                    fontWeight: 700,
                    color: isActive ? node.color : hasRun ? "#A0B8D8" : "#5470A0",
                    marginBottom: "3px",
                    transition: "color 0.3s",
                    lineHeight: 1,
                  }}
                >
                  {node.label}
                </p>

                {/* Description */}
                <p
                  style={{
                    fontSize: "9px",
                    color: "#3D5888",
                    lineHeight: 1.45,
                    marginBottom: state ? "7px" : "0",
                  }}
                >
                  {node.description}
                </p>

                {/* Last event chip */}
                {state && (
                  <div
                    style={{
                      fontSize: "8px",
                      fontFamily: "JetBrains Mono, monospace",
                      color: isActive ? node.color : "#4A6285",
                      background: isActive ? `${node.color}10` : "#0A1221",
                      border: `1px solid ${isActive ? node.color + "30" : "#192D4A"}`,
                      borderRadius: "4px",
                      padding: "2px 5px",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                      transition: "all 0.3s",
                    }}
                    title={state.lastEvent.message}
                  >
                    {state.lastEvent.event_type}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Legend */}
      <div
        className="flex flex-wrap items-center gap-5 mt-4 pt-4"
        style={{ borderTop: "1px solid #101E33" }}
      >
        <div className="flex items-center gap-2">
          <span
            style={{
              fontSize: "8px",
              fontWeight: 700,
              padding: "2px 6px",
              borderRadius: "4px",
              background: "rgba(129,140,248,0.12)",
              border: "1px solid rgba(129,140,248,0.25)",
              color: "#A5B4FC",
            }}
          >
            AI
          </span>
          <span style={{ fontSize: "11px", color: "#5470A0" }}>
            OpenAI gpt-4o-mini — Diagnosis & Decision nodes
          </span>
        </div>
        <div className="flex items-center gap-2">
          <div
            style={{
              width: "6px",
              height: "6px",
              borderRadius: "50%",
              background: "#34D399",
              boxShadow: "0 0 6px rgba(52,211,153,0.7)",
            }}
          />
          <span style={{ fontSize: "11px", color: "#5470A0" }}>Node active within last 30 s</span>
        </div>
        <div className="flex items-center gap-2" style={{ marginLeft: "auto" }}>
          <span style={{ fontSize: "11px", color: "#3D5888", fontFamily: "JetBrains Mono" }}>
            Monitoring → Diagnosis → Decision → Training → Evaluation
          </span>
        </div>
      </div>
    </div>
  );
}
