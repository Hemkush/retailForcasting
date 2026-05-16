import { useState } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import Badge from "../components/ui/Badge";
import KPICard from "../components/ui/KPICard";
import { useAgentEvents } from "../hooks/useAgentEvents";
import { useKPIs, type KPIPeriod } from "../hooks/useKPIs";
import type { AgentEvent } from "../types/api";
import { apiClient } from "../lib/axios";

const PERIODS: KPIPeriod[] = ["7d", "14d", "30d", "60d", "90d"];

function fmt(ts: string) {
  return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function DarkBarTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: "#0D1828", border: "1px solid #213557", borderRadius: "8px",
      padding: "10px 12px", fontFamily: "JetBrains Mono, monospace", fontSize: "11px",
    }}>
      <p style={{ color: "#A0B8D8", fontFamily: "Outfit", fontSize: "12px", marginBottom: "4px" }}>{label}</p>
      <p style={{ color: "#67E8F9" }}>{payload[0].value}% MAPE</p>
    </div>
  );
}

export default function Dashboard() {
  const [period, setPeriod] = useState<KPIPeriod>("30d");
  const { data, isLoading } = useKPIs(period);
  const [events, setEvents] = useState<AgentEvent[]>([]);
  const { connected: wsConnected } = useAgentEvents((e) =>
    setEvents((prev) => [e, ...prev].slice(0, 30))
  );

  const [simulating, setSimulating] = useState(false);
  async function triggerSimulate() {
    setSimulating(true);
    try {
      await apiClient.post("/api/v1/agents/simulate");
    } finally {
      setTimeout(() => setSimulating(false), 14000);
    }
  }

  const storeChartData = data
    ? Object.entries(data.mape_by_store)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 10)
        .map(([store, mape]) => ({ store, mape: parseFloat((mape * 100).toFixed(2)) }))
    : [];

  const topStores = storeChartData.slice(0, 5);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div className="flex items-center justify-between">
        <div>
          <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
            Overview
          </h1>
          <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
            Forecast performance &amp; system health
          </p>
        </div>
        {/* Period selector */}
        <div
          className="flex gap-0.5 p-1 rounded-lg"
          style={{ background: "#0D1828", border: "1px solid #192D4A" }}
        >
          {PERIODS.map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              style={{
                padding: "4px 12px",
                borderRadius: "6px",
                fontSize: "12px",
                fontWeight: 500,
                border: "none",
                cursor: "pointer",
                transition: "all 0.15s",
                background: period === p ? "#192D4A" : "transparent",
                color:      period === p ? "#38BDF8" : "#5470A0",
                boxShadow:  period === p ? "0 0 0 1px rgba(56,189,248,0.2)" : "none",
              }}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {/* ── KPI cards ──────────────────────────────────────────────────────── */}
      {isLoading ? (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div
              key={i}
              className="rounded-xl h-28"
              style={{ background: "#0A1221", border: "1px solid #192D4A", animation: "pulse 1.5s ease-in-out infinite" }}
            />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <KPICard
            title="Avg MAPE"
            value={data?.mape_avg != null ? (data.mape_avg * 100).toFixed(2) : null}
            unit="%"
            description="Mean absolute % error"
            accent="sky"
            info={{
              what: "Mean Absolute Percentage Error — average forecast error expressed as a percentage of actual sales.",
              formula: "|actual − forecast| / actual × 100",
              meaning: "Lower is better. Below 10% is excellent; 10–20% is acceptable for retail. Rising MAPE triggers autonomous retraining.",
            }}
          />
          <KPICard
            title="Models Retrained"
            value={data?.models_retrained ?? null}
            description={`Last ${period}`}
            accent="violet"
            info={{
              what: "Number of times the forecasting model was automatically retrained by the agent pipeline in the selected period.",
              meaning: "Frequent retraining may indicate persistent drift. The circuit breaker opens after 3 consecutive failed retrains to protect forecast quality.",
            }}
          />
          <KPICard
            title="Drift Events"
            value={data?.drift_events ?? null}
            description="Alerts triggered"
            accent="amber"
            info={{
              what: "Count of statistical distribution shifts detected by Evidently AI using Population Stability Index (PSI).",
              formula: "PSI = Σ (actual% − expected%) × ln(actual% / expected%)",
              meaning: "PSI > 0.2 triggers a HIGH alert. Drift can signal promotions, seasonality changes, or data quality issues that the model hasn't seen.",
            }}
          />
          <KPICard
            title="Overrides Applied"
            value={data?.overrides_applied ?? null}
            description="Planner corrections"
            accent="emerald"
            info={{
              what: "Number of manual forecast corrections submitted by a PLANNER — e.g. for promotions, supply constraints, or local knowledge not in the data.",
              meaning: "Overrides are tracked retrospectively. When actual sales arrive, override accuracy is compared to the model forecast to validate planner judgement.",
            }}
          />
        </div>
      )}

      {/* ── Business Impact ────────────────────────────────────────────────── */}
      {data && (() => {
        const ARIMA_BASELINE = 0.20;
        const PERIOD_DAYS: Record<string, number> = { "7d": 7, "14d": 14, "30d": 30, "60d": 60, "90d": 90 };
        const days = PERIOD_DAYS[period] ?? 30;
        const mapeNow = data.mape_avg ?? ARIMA_BASELINE;
        const improvementPP = Math.max(0, (ARIMA_BASELINE - mapeNow) * 100);
        const numStores = Math.max(Object.keys(data.mape_by_store).length, 1);
        const capPeriod = Math.round(improvementPP * 25_000 * numStores * (days / 365));
        const autonomyRate = data.agent_decisions > 0
          ? Math.round((data.agent_decisions - data.human_review_routed) / data.agent_decisions * 100)
          : null;
        const hoursRecovered = data.models_retrained * 334;

        return (
          <div>
            <div className="flex items-center justify-between mb-3">
              <p className="section-label">Business Impact</p>
              <span style={{ fontSize: "10px", color: "#3D5888" }}>
                Estimates based on industry benchmarks · ARIMA baseline = 20% MAPE · $420 avg inventory value/SKU · 200 SKUs
              </span>
            </div>
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">

              {/* Working capital release */}
              <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid rgba(52,211,153,0.2)" }}>
                <div className="flex items-center gap-2 mb-1">
                  <svg width="14" height="14" viewBox="0 0 20 20" fill="none">
                    <rect x="2" y="5" width="16" height="12" rx="2" stroke="#34D399" strokeWidth="1.5" />
                    <path d="M6 5V4a2 2 0 014 0v1M10 10v3M8.5 11.5h3" stroke="#34D399" strokeWidth="1.5" strokeLinecap="round" />
                  </svg>
                  <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.07em", textTransform: "uppercase", color: "#34D399" }}>
                    Est. Working Capital Release
                  </p>
                </div>
                <p style={{ fontFamily: "JetBrains Mono, monospace", fontSize: "28px", fontWeight: 700, color: "#EBF4FF", letterSpacing: "-0.03em", marginTop: "8px" }}>
                  {capPeriod > 0 ? `$${(capPeriod / 1_000).toFixed(0)}K` : "—"}
                </p>
                <p style={{ fontSize: "11px", color: "#5470A0", marginTop: "4px" }}>
                  This period · {improvementPP.toFixed(1)}pp vs ARIMA baseline · {numStores} store{numStores !== 1 ? "s" : ""}
                </p>
                <div style={{ marginTop: "10px", padding: "8px 10px", borderRadius: "8px", background: "rgba(52,211,153,0.05)", border: "1px solid rgba(52,211,153,0.12)" }}>
                  <p style={{ fontSize: "11px", color: "#5470A0", lineHeight: 1.5 }}>
                    Each 1pp MAPE improvement ≈ $25K safety stock release per store/yr. Lower forecast error means less buffer inventory needed.
                  </p>
                </div>
              </div>

              {/* Autonomy rate */}
              <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid rgba(56,189,248,0.2)" }}>
                <div className="flex items-center gap-2 mb-1">
                  <svg width="14" height="14" viewBox="0 0 20 20" fill="none">
                    <circle cx="10" cy="10" r="7.5" stroke="#38BDF8" strokeWidth="1.5" />
                    <path d="M10 7v3l2 2" stroke="#38BDF8" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.07em", textTransform: "uppercase", color: "#38BDF8" }}>
                    AI Autonomy Rate
                  </p>
                </div>
                <p style={{ fontFamily: "JetBrains Mono, monospace", fontSize: "28px", fontWeight: 700, color: "#EBF4FF", letterSpacing: "-0.03em", marginTop: "8px" }}>
                  {autonomyRate !== null ? `${autonomyRate}%` : "—"}
                </p>
                <p style={{ fontSize: "11px", color: "#5470A0", marginTop: "4px" }}>
                  {data.agent_decisions - data.human_review_routed} of {data.agent_decisions} decisions resolved without human input
                </p>
                <div style={{ marginTop: "10px", padding: "8px 10px", borderRadius: "8px", background: "rgba(56,189,248,0.05)", border: "1px solid rgba(56,189,248,0.12)" }}>
                  <p style={{ fontSize: "11px", color: "#5470A0", lineHeight: 1.5 }}>
                    {data.human_review_routed} decision{data.human_review_routed !== 1 ? "s" : ""} escalated to human review — always for EXTERNAL_SHOCK and DATA_QUALITY root causes.
                  </p>
                </div>
              </div>

              {/* Planner hours recovered */}
              <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid rgba(165,180,252,0.2)" }}>
                <div className="flex items-center gap-2 mb-1">
                  <svg width="14" height="14" viewBox="0 0 20 20" fill="none">
                    <path d="M4 10l4 4 8-8" stroke="#A5B4FC" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.07em", textTransform: "uppercase", color: "#A5B4FC" }}>
                    Planner Hours Recovered
                  </p>
                </div>
                <p style={{ fontFamily: "JetBrains Mono, monospace", fontSize: "28px", fontWeight: 700, color: "#EBF4FF", letterSpacing: "-0.03em", marginTop: "8px" }}>
                  {hoursRecovered > 0 ? `${hoursRecovered.toLocaleString()}h` : "—"}
                </p>
                <p style={{ fontSize: "11px", color: "#5470A0", marginTop: "4px" }}>
                  {data.models_retrained} retraining cycle{data.models_retrained !== 1 ? "s" : ""} automated · ~2 weeks each if done manually
                </p>
                <div style={{ marginTop: "10px", padding: "8px 10px", borderRadius: "8px", background: "rgba(165,180,252,0.05)", border: "1px solid rgba(165,180,252,0.12)" }}>
                  <p style={{ fontSize: "11px", color: "#5470A0", lineHeight: 1.5 }}>
                    Manual ML retraining cycle: data prep + training run + validation + deployment ≈ 80–336 hours. Autonomous cycle: &lt; 2 hours.
                  </p>
                </div>
              </div>

            </div>
          </div>
        );
      })()}

      {/* ── Charts row ─────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">

        {/* MAPE by store */}
        <div
          className="lg:col-span-2 rounded-xl p-5"
          style={{ background: "#0A1221", border: "1px solid #192D4A" }}
        >
          <p className="section-label mb-1">Forecast Error by Store</p>
          <p style={{ color: "#3D5888", fontSize: "11px", marginBottom: "16px" }}>
            MAPE % — top 10 stores sorted by error
          </p>
          {storeChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={storeChartData} margin={{ top: 4, right: 8, left: -16, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
                <XAxis
                  dataKey="store"
                  tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                  angle={-30}
                  textAnchor="end"
                  interval={0}
                  axisLine={{ stroke: "#192D4A" }}
                  tickLine={false}
                />
                <YAxis
                  tickFormatter={(v) => `${v}%`}
                  tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip content={<DarkBarTooltip />} />
                <Bar dataKey="mape" name="MAPE" radius={[3, 3, 0, 0]}>
                  {storeChartData.map((entry, i) => (
                    <Cell
                      key={i}
                      fill={
                        entry.mape > 15
                          ? "rgba(239,68,68,0.7)"
                          : entry.mape > 10
                          ? "rgba(251,191,36,0.7)"
                          : "rgba(56,189,248,0.6)"
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div
              className="h-48 flex items-center justify-center rounded-lg"
              style={{ background: "#0D1828", border: "1px dashed #192D4A", color: "#3D5888", fontSize: "13px" }}
            >
              No store data for this period
            </div>
          )}
        </div>

        {/* Right column */}
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {/* Top 5 stores */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
            <p className="section-label mb-4">Top 5 Stores by Error</p>
            {topStores.length > 0 ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                {topStores.map(({ store, mape }) => (
                  <div key={store} className="flex items-center gap-3">
                    <span
                      className="font-mono text-xs shrink-0"
                      style={{ color: "#7090BC", width: "40px", fontFamily: "JetBrains Mono" }}
                    >
                      {store}
                    </span>
                    <div className="flex-1 rounded-full h-1.5" style={{ background: "#101E33" }}>
                      <div
                        className="h-1.5 rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.min(mape * 4, 100)}%`,
                          background:
                            mape > 15
                              ? "rgba(239,68,68,0.8)"
                              : mape > 10
                              ? "rgba(251,191,36,0.8)"
                              : "rgba(56,189,248,0.8)",
                          boxShadow:
                            mape > 15
                              ? "0 0 6px rgba(239,68,68,0.5)"
                              : mape > 10
                              ? "0 0 6px rgba(251,191,36,0.5)"
                              : "0 0 6px rgba(56,189,248,0.5)",
                        }}
                      />
                    </div>
                    <span
                      className="font-mono text-xs shrink-0"
                      style={{ color: "#CDE0F2", width: "36px", textAlign: "right", fontFamily: "JetBrains Mono" }}
                    >
                      {mape}%
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p style={{ color: "#3D5888", fontSize: "12px" }}>No data</p>
            )}
          </div>

          {/* Review queue mini-summary */}
          {data?.review_queue && (
            <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
              <p className="section-label mb-4">Review Queue</p>
              <div className="grid grid-cols-2 gap-2">
                {[
                  { label: "Pending",  value: data.review_queue.pending,  color: "#FBBF24", bg: "rgba(251,191,36,0.06)",  border: "rgba(251,191,36,0.15)"  },
                  { label: "Approved", value: data.review_queue.approved, color: "#34D399", bg: "rgba(52,211,153,0.06)",  border: "rgba(52,211,153,0.15)"  },
                  { label: "Rejected", value: data.review_queue.rejected, color: "#F87171", bg: "rgba(239,68,68,0.06)",   border: "rgba(239,68,68,0.15)"   },
                  { label: "Total",    value: data.review_queue.total,    color: "#67E8F9", bg: "rgba(56,189,248,0.06)",  border: "rgba(56,189,248,0.15)"  },
                ].map(({ label, value, color, bg, border }) => (
                  <div key={label} className="rounded-lg p-3" style={{ background: bg, border: `1px solid ${border}` }}>
                    <p className="font-mono font-600 text-lg" style={{ color, fontFamily: "JetBrains Mono", fontWeight: 600 }}>
                      {value}
                    </p>
                    <p style={{ fontSize: "10px", color: "#5470A0", marginTop: "2px" }}>{label}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* ── Agent decisions summary ─────────────────────────────────────────── */}
      {data && (
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
          {[
            { label: "Agent Decisions", value: data.agent_decisions.toLocaleString(), mono: true },
            { label: "Routed to Human", value: String(data.human_review_routed), mono: true },
            {
              label: "Period",
              value: `${new Date(data.window.start).toLocaleDateString()} – ${new Date(data.window.end).toLocaleDateString()}`,
              mono: false,
              span: true,
            },
          ].map(({ label, value, mono, span }) => (
            <div
              key={label}
              className={`rounded-xl p-5 ${span ? "col-span-2 lg:col-span-1" : ""}`}
              style={{ background: "#0A1221", border: "1px solid #192D4A" }}
            >
              <p className="section-label mb-2">{label}</p>
              <p
                style={{
                  color: "#CDE0F2",
                  fontSize: mono ? "24px" : "14px",
                  fontWeight: mono ? 700 : 500,
                  fontFamily: mono ? "JetBrains Mono, monospace" : "Outfit, sans-serif",
                  letterSpacing: mono ? "-0.02em" : "normal",
                }}
              >
                {value}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* ── Live event feed ─────────────────────────────────────────────────── */}
      <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
        <div
          className="flex items-center justify-between px-5 py-4"
          style={{ borderBottom: "1px solid #101E33" }}
        >
          <p className="section-label">Live Agent Events</p>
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
              }}
            >
              {simulating ? "Simulating…" : "▶ Simulate Run"}
            </button>
            <span className="flex items-center gap-2 text-xs" style={{ color: wsConnected ? "#34D399" : "#5470A0" }}>
              <span
                style={{
                  display: "inline-block",
                  width: "6px",
                  height: "6px",
                  borderRadius: "50%",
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
          <div className="flex items-center justify-center py-12">
            <p style={{ color: "#3D5888", fontSize: "13px" }}>
              Waiting for agent activity…
            </p>
          </div>
        ) : (
          <div style={{ maxHeight: "240px", overflowY: "auto", padding: "8px 0" }}>
            {events.map((e, i) => (
              <div
                key={i}
                className="flex items-start gap-3 px-5 py-3 transition-colors"
                style={{ borderBottom: "1px solid #0D1828" }}
                onMouseEnter={(el) => ((el.currentTarget as HTMLDivElement).style.background = "rgba(56,189,248,0.03)")}
                onMouseLeave={(el) => ((el.currentTarget as HTMLDivElement).style.background = "transparent")}
              >
                <Badge severity={e.severity} />
                <div className="flex-1 min-w-0">
                  <p style={{ fontSize: "13px", color: "#A0B8D8", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {e.message}
                  </p>
                  <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "2px", fontFamily: "JetBrains Mono" }}>
                    {e.event_type} · {fmt(e.timestamp)}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
