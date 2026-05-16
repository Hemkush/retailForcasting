import { useState } from "react";
import Badge from "../components/ui/Badge";
import DriftChart from "../components/charts/DriftChart";
import { useDriftAlerts } from "../hooks/useDrift";
import type { DriftAlert } from "../types/api";

const SEVERITIES = ["ALL", "HIGH", "MEDIUM", "LOW"] as const;
type SeverityFilter = typeof SEVERITIES[number];

function formatDate(ts: string) {
  return new Date(ts).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function Drift() {
  const [severityFilter, setSeverityFilter] = useState<SeverityFilter>("ALL");
  const [storeFilter,    setStoreFilter]    = useState("");
  const [showResolved,   setShowResolved]   = useState(false);
  const [selectedStore,  setSelectedStore]  = useState<string | null>(null);

  const { data: alerts = [], isLoading } = useDriftAlerts({ resolved: showResolved });

  const filtered = alerts.filter((a) => {
    if (!showResolved && a.resolved) return false;
    if (severityFilter !== "ALL" && a.severity !== severityFilter) return false;
    if (storeFilter && !a.store_id.toLowerCase().includes(storeFilter.toLowerCase())) return false;
    return true;
  });

  const chartData = Object.values(
    filtered.reduce<Record<string, { feature: string; psi: number }>>((acc, a) => {
      const key = a.store_id;
      if (!acc[key] || a.psi_score > acc[key].psi) {
        acc[key] = { feature: a.store_id, psi: a.psi_score };
      }
      return acc;
    }, {})
  ).sort((a, b) => b.psi - a.psi).slice(0, 12);

  const highCount = alerts.filter((a) => !a.resolved && a.severity === "HIGH").length;
  const medCount  = alerts.filter((a) => !a.resolved && a.severity === "MEDIUM").length;

  const SEV_COLORS: Record<string, { color: string; bg: string; border: string }> = {
    ALL:    { color: "#38BDF8",  bg: "rgba(56,189,248,0.08)",  border: "rgba(56,189,248,0.2)"  },
    HIGH:   { color: "#F87171",  bg: "rgba(239,68,68,0.08)",   border: "rgba(239,68,68,0.2)"   },
    MEDIUM: { color: "#FBBF24",  bg: "rgba(251,191,36,0.08)",  border: "rgba(251,191,36,0.2)"  },
    LOW:    { color: "#6EE7B7",  bg: "rgba(52,211,153,0.08)",  border: "rgba(52,211,153,0.2)"  },
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div className="flex items-start justify-between">
        <div>
          <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
            Drift Monitoring
          </h1>
          {(highCount > 0 || medCount > 0) ? (
            <p style={{ fontSize: "12px", color: "#F87171", marginTop: "2px" }}>
              {highCount > 0 && `${highCount} HIGH`}
              {highCount > 0 && medCount > 0 && " · "}
              {medCount > 0 && `${medCount} MEDIUM`}
              {" "}alert{highCount + medCount !== 1 ? "s" : ""} require attention
            </p>
          ) : (
            <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
              Distribution health &amp; PSI surveillance
            </p>
          )}
        </div>
      </div>

      {/* ── Filter bar ─────────────────────────────────────────────────────── */}
      <div className="flex flex-wrap items-center gap-3">
        {/* Severity tabs */}
        <div className="flex gap-1 p-1 rounded-lg" style={{ background: "#0D1828", border: "1px solid #192D4A" }}>
          {SEVERITIES.map((s) => {
            const sc = SEV_COLORS[s];
            const active = severityFilter === s;
            return (
              <button
                key={s}
                onClick={() => setSeverityFilter(s)}
                style={{
                  padding: "4px 12px",
                  borderRadius: "6px",
                  fontSize: "11px",
                  fontWeight: 600,
                  border: active ? `1px solid ${sc.border}` : "1px solid transparent",
                  cursor: "pointer",
                  transition: "all 0.15s",
                  color:      active ? sc.color : "#5470A0",
                  background: active ? sc.bg    : "transparent",
                }}
              >
                {s}
              </button>
            );
          })}
        </div>

        {/* Store filter */}
        <input
          style={{
            border: "1px solid #192D4A", borderRadius: "8px", padding: "6px 12px",
            fontSize: "13px", background: "#0D1828", color: "#CDE0F2", width: "160px",
          }}
          value={storeFilter}
          onChange={(e) => setStoreFilter(e.target.value)}
          placeholder="Filter by store…"
        />

        {/* Resolved toggle */}
        <label className="flex items-center gap-2 cursor-pointer" style={{ fontSize: "12px", color: "#7090BC" }}>
          <input
            type="checkbox"
            checked={showResolved}
            onChange={(e) => setShowResolved(e.target.checked)}
          />
          Show resolved
        </label>

        <span style={{ marginLeft: "auto", fontSize: "11px", color: "#3D5888", fontFamily: "JetBrains Mono" }}>
          {filtered.length} alerts
        </span>
      </div>

      {/* ── PSI chart ──────────────────────────────────────────────────────── */}
      {chartData.length > 0 && (
        <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
          <p className="section-label mb-1">PSI Score by Store</p>
          <p style={{ color: "#3D5888", fontSize: "11px", marginBottom: "16px" }}>
            Peak unresolved alert per store — threshold 0.2
          </p>
          <DriftChart data={chartData} />
        </div>
      )}

      {/* ── Alerts table ───────────────────────────────────────────────────── */}
      <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
        <div style={{ overflowX: "auto" }}>
          <table className="table-dark" style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
            <thead>
              <tr>
                {["Time", "Store", "Item", "Type", "PSI", "Severity", "Status", "Report"].map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading
                ? [...Array(5)].map((_, i) => (
                    <tr key={i}>
                      {[...Array(8)].map((_, j) => (
                        <td key={j}>
                          <div style={{ height: "16px", borderRadius: "4px", background: "#0D1828", animation: "pulse 1.5s ease-in-out infinite" }} />
                        </td>
                      ))}
                    </tr>
                  ))
                : filtered.length === 0
                ? (
                    <tr>
                      <td colSpan={8} style={{ padding: "40px", textAlign: "center", color: "#3D5888", fontSize: "13px" }}>
                        No drift alerts match the current filters.
                      </td>
                    </tr>
                  )
                : filtered.map((alert: DriftAlert) => (
                    <tr key={alert.id}>
                      <td className="td-mono" style={{ whiteSpace: "nowrap", color: "#5470A0" }}>
                        {formatDate(alert.created_at)}
                      </td>
                      <td className="td-primary">{alert.store_id}</td>
                      <td style={{ maxWidth: "140px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", color: "#7090BC", fontSize: "12px" }}>
                        {alert.item_id}
                      </td>
                      <td style={{ color: "#7090BC", fontSize: "12px" }}>{alert.drift_type}</td>
                      <td className="td-mono" style={{ color: "#67E8F9" }}>{alert.psi_score.toFixed(3)}</td>
                      <td><Badge severity={alert.severity} /></td>
                      <td>
                        {alert.resolved
                          ? <span style={{ fontSize: "11px", color: "#3D5888" }}>Resolved</span>
                          : <span style={{ fontSize: "11px", fontWeight: 600, color: "#F87171" }}>Active</span>
                        }
                      </td>
                      <td>
                        <button
                          onClick={() => setSelectedStore(selectedStore === alert.store_id ? null : alert.store_id)}
                          style={{
                            fontSize: "12px", fontWeight: 500, background: "transparent", border: "none",
                            cursor: "pointer", color: "#38BDF8", textDecoration: "none",
                          }}
                          onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.textDecoration = "underline")}
                          onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.textDecoration = "none")}
                        >
                          {selectedStore === alert.store_id ? "Hide" : "View →"}
                        </button>
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* ── Inline drift report panel ───────────────────────────────────────── */}
      {selectedStore && (() => {
        const storeAlerts = alerts.filter((a) => a.store_id === selectedStore);
        const maxPSI = Math.max(...storeAlerts.map((a) => a.psi_score), 0.25);
        return (
          <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
            {/* header */}
            <div className="flex items-center justify-between px-5 py-4" style={{ borderBottom: "1px solid #101E33" }}>
              <div>
                <p className="section-label">Evidently Drift Report — {selectedStore}</p>
                <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "2px" }}>
                  Generated by Evidently AI · PSI threshold 0.20 · {storeAlerts.length} feature{storeAlerts.length !== 1 ? "s" : ""} monitored
                </p>
              </div>
              <button
                onClick={() => setSelectedStore(null)}
                style={{ fontSize: "12px", color: "#5470A0", background: "transparent", border: "none", cursor: "pointer" }}
                onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.color = "#F87171")}
                onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.color = "#5470A0")}
              >
                Close ×
              </button>
            </div>

            {/* summary row */}
            <div className="flex gap-6 px-5 py-4" style={{ borderBottom: "1px solid #101E33", flexWrap: "wrap" }}>
              {[
                { label: "Store",         value: selectedStore },
                { label: "HIGH alerts",   value: storeAlerts.filter((a) => a.severity === "HIGH").length,   color: "#F87171" },
                { label: "MEDIUM alerts", value: storeAlerts.filter((a) => a.severity === "MEDIUM").length, color: "#FBBF24" },
                { label: "Peak PSI",      value: Math.max(...storeAlerts.map((a) => a.psi_score)).toFixed(3), color: "#F87171" },
                { label: "Status",        value: storeAlerts.some((a) => !a.resolved) ? "Drift Active" : "No Active Drift",
                  color: storeAlerts.some((a) => !a.resolved) ? "#F87171" : "#6EE7B7" },
              ].map(({ label, value, color }) => (
                <div key={label}>
                  <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#3D5888" }}>{label}</p>
                  <p style={{ fontSize: "15px", fontWeight: 600, color: color ?? "#EBF4FF", fontFamily: "JetBrains Mono, monospace", marginTop: "2px" }}>{value}</p>
                </div>
              ))}
            </div>

            {/* PSI bar chart */}
            <div className="px-5 py-4" style={{ borderBottom: "1px solid #101E33" }}>
              <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#3D5888", marginBottom: "12px" }}>
                PSI Score by Feature / SKU
              </p>
              <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                {storeAlerts.map((a) => {
                  const pct = (a.psi_score / maxPSI) * 100;
                  const barColor = a.severity === "HIGH" ? "#F87171" : a.severity === "MEDIUM" ? "#FBBF24" : "#6EE7B7";
                  return (
                    <div key={a.id} style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                      <span style={{ fontSize: "11px", fontFamily: "JetBrains Mono, monospace", color: "#7090BC", width: "160px", flexShrink: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                        {a.item_id}
                      </span>
                      <div style={{ flex: 1, background: "#0D1828", borderRadius: "4px", height: "8px", overflow: "hidden" }}>
                        <div style={{ width: `${pct}%`, height: "100%", background: barColor, borderRadius: "4px", transition: "width 0.4s ease" }} />
                      </div>
                      <span style={{ fontSize: "11px", fontFamily: "JetBrains Mono, monospace", color: barColor, width: "44px", textAlign: "right", flexShrink: 0 }}>
                        {a.psi_score.toFixed(3)}
                      </span>
                      <span style={{ fontSize: "10px", color: "#3D5888", width: "90px", flexShrink: 0 }}>{a.drift_type}</span>
                      <Badge severity={a.severity} />
                    </div>
                  );
                })}
              </div>
              {/* threshold line label */}
              <p style={{ fontSize: "10px", color: "#3D5888", marginTop: "10px" }}>
                ▸ PSI &gt; 0.20 = distribution shift detected &nbsp;|&nbsp; PSI &gt; 0.25 = severe shift (HIGH)
              </p>
            </div>

            {/* details table */}
            <div style={{ overflowX: "auto" }}>
              <table className="table-dark" style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    {["SKU / Feature", "Drift Type", "PSI Score", "Severity", "Detected At", "Status"].map((h) => (
                      <th key={h}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {storeAlerts.map((a) => (
                    <tr key={a.id}>
                      <td className="td-mono" style={{ color: "#CDE0F2", fontSize: "12px" }}>{a.item_id}</td>
                      <td style={{ color: "#7090BC", fontSize: "12px" }}>{a.drift_type}</td>
                      <td className="td-mono" style={{ color: "#67E8F9" }}>{a.psi_score.toFixed(3)}</td>
                      <td><Badge severity={a.severity} /></td>
                      <td className="td-mono" style={{ color: "#5470A0", fontSize: "11px" }}>{formatDate(a.created_at)}</td>
                      <td>
                        {a.resolved
                          ? <span style={{ fontSize: "11px", color: "#3D5888" }}>Resolved</span>
                          : <span style={{ fontSize: "11px", fontWeight: 600, color: "#F87171" }}>Active</span>
                        }
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="px-5 py-3" style={{ background: "#060B17" }}>
              <p style={{ fontSize: "10px", color: "#3D5888" }}>
                Report generated by Evidently AI OSS · Population Stability Index (PSI) computed over 30-day rolling window vs. 90-day baseline · Monitoring cycle: every 60 minutes via Prefect
              </p>
            </div>
          </div>
        );
      })()}
    </div>
  );
}
