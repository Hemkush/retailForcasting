import { useEffect, useState } from "react";
import { Bot, RefreshCw } from "lucide-react";
import ForecastChart from "../components/charts/ForecastChart";
import SlideOver from "../components/ui/SlideOver";
import { useForecastAccuracy, useForecasts } from "../hooks/useForecasts";
import { useForecastActuals, useOverrides, useSubmitOverride } from "../hooks/useOverrides";
import { useAuthStore } from "../store/authStore";
import type { ForecastPoint } from "../types/api";

const STORES   = ["CA_1","CA_2","CA_3","CA_4","TX_1","TX_2","TX_3","WI_1","WI_2","WI_3"];
const HORIZONS = [7, 14, 28, 60, 90] as const;

const ITEMS_BY_CATEGORY: Record<string, string[]> = {
  FOODS: [
    "FOODS_1_001","FOODS_1_002","FOODS_1_003","FOODS_1_004","FOODS_1_005",
    "FOODS_1_006","FOODS_1_007",
    "FOODS_2_001","FOODS_2_002","FOODS_2_003","FOODS_2_004","FOODS_2_005",
    "FOODS_2_006","FOODS_2_007",
    "FOODS_3_001","FOODS_3_002","FOODS_3_003","FOODS_3_004","FOODS_3_005",
    "FOODS_3_006",
  ],
  HOUSEHOLD: [
    "HOUSEHOLD_1_001","HOUSEHOLD_1_002","HOUSEHOLD_1_003","HOUSEHOLD_1_004","HOUSEHOLD_1_005",
    "HOUSEHOLD_1_006","HOUSEHOLD_1_007","HOUSEHOLD_1_008",
    "HOUSEHOLD_2_001","HOUSEHOLD_2_002","HOUSEHOLD_2_003","HOUSEHOLD_2_004","HOUSEHOLD_2_005",
    "HOUSEHOLD_2_006","HOUSEHOLD_2_007",
  ],
  HOBBIES: [
    "HOBBIES_1_001","HOBBIES_1_002","HOBBIES_1_003","HOBBIES_1_004","HOBBIES_1_005",
    "HOBBIES_1_006","HOBBIES_1_007","HOBBIES_1_008",
    "HOBBIES_2_001","HOBBIES_2_002","HOBBIES_2_003","HOBBIES_2_004","HOBBIES_2_005",
    "HOBBIES_2_006","HOBBIES_2_007",
  ],
};
type Horizon   = typeof HORIZONS[number];

const ACCURACY_DAYS = [7, 14, 30, 60, 90] as const;
type AccDays = typeof ACCURACY_DAYS[number];

const REASON_OPTIONS = [
  { value: "PROMO_NOT_IN_DATA", label: "Promo not in data"  },
  { value: "LOCAL_KNOWLEDGE",   label: "Local knowledge"    },
  { value: "SUPPLY_CONSTRAINT", label: "Supply constraint"  },
  { value: "OTHER",             label: "Other"              },
] as const;

const REASON_LABELS: Record<string, string> = Object.fromEntries(
  REASON_OPTIONS.map(({ value, label }) => [value, label])
);

function fmt(d: string) {
  return new Date(d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}
function fmtMape(v: number | null | undefined) {
  return v != null ? `${(v * 100).toFixed(2)}%` : "—";
}

const inputStyle = {
  border: "1px solid #192D4A",
  borderRadius: "8px",
  padding: "7px 12px",
  fontSize: "13px",
  background: "#0D1828",
  color: "#CDE0F2",
  fontFamily: "Outfit, sans-serif",
  width: "100%",
  boxSizing: "border-box" as const,
};

export default function Forecasts() {
  const { user, token } = useAuthStore();
  const role      = user?.role;
  const isPlanner = role === "PLANNER";

  const [storeId,  setStoreId]  = useState("CA_1");
  const [itemId,   setItemId]   = useState("FOODS_1_001");
  const [horizon,  setHorizon]  = useState<Horizon>(28);
  const [accDays,  setAccDays]  = useState<AccDays>(30);

  const [panelOpen,      setPanelOpen]      = useState(false);
  const [selectedPoint,  setSelectedPoint]  = useState<ForecastPoint | null>(null);
  const [overrideValue,  setOverrideValue]  = useState("");
  const [reason,         setReason]         = useState("");
  const [notes,          setNotes]          = useState("");

  const [narrative,             setNarrative]             = useState("");
  const [isGeneratingNarrative, setIsGeneratingNarrative] = useState(false);

  type AdvisorResult = {
    recommendation: string;
    confidence: "HIGH" | "MEDIUM" | "LOW";
    percentile: number | null;
    avg_lift_pct: number | null;
    sample_count: number;
  };
  const [advisorResult,    setAdvisorResult]    = useState<AdvisorResult | null>(null);
  const [isLoadingAdvisor, setIsLoadingAdvisor] = useState(false);

  // Reset narrative whenever the selected series changes
  useEffect(() => { setNarrative(""); }, [storeId, itemId, horizon]);

  // Reset advisor result when override inputs change
  useEffect(() => { setAdvisorResult(null); }, [overrideValue, reason]);

  const { data, isLoading, isError } = useForecasts(storeId, itemId, horizon);
  const { data: accuracy,  isLoading: accLoading } = useForecastAccuracy(storeId, itemId, accDays);
  const { data: overrides  = [] }                   = useOverrides(storeId, itemId);
  const { data: actuals    = [], isLoading: actualsLoading } = useForecastActuals(storeId, itemId, 28);
  const submitOverride = useSubmitOverride();

  const metric        = accuracy?.metrics[0];
  const overrideCount = data?.forecasts.filter((f) => f.is_override).length ?? 0;
  const modelName     = data?.forecasts[0]?.model ?? "—";

  function openPanel(point: ForecastPoint) {
    setSelectedPoint(point);
    setOverrideValue("");
    setReason("");
    setNotes("");
    setAdvisorResult(null);
    setPanelOpen(true);
  }

  async function getAdvisorAdvice() {
    if (!selectedPoint || !reason || !overrideValue) return;
    const parsed = parseFloat(overrideValue);
    if (isNaN(parsed) || parsed < 0) return;
    setIsLoadingAdvisor(true);
    setAdvisorResult(null);
    try {
      const res = await fetch("/api/v1/overrides/advisor", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          store_id: storeId,
          item_id: itemId,
          override_date: selectedPoint.date,
          proposed_value: parsed,
          model_forecast: selectedPoint.forecast,
          reason,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setAdvisorResult(await res.json());
    } catch {
      setAdvisorResult({
        recommendation: "Unable to get AI advice — check that the backend is running and OPENAI_API_KEY is set.",
        confidence: "LOW",
        percentile: null,
        avg_lift_pct: null,
        sample_count: 0,
      });
    } finally {
      setIsLoadingAdvisor(false);
    }
  }

  function closePanel() { setPanelOpen(false); setSelectedPoint(null); }

  async function generateNarrative() {
    if (!data?.forecasts.length || isGeneratingNarrative) return;
    setNarrative("");
    setIsGeneratingNarrative(true);

    const pts = data.forecasts;
    const values = pts.map((p) => p.forecast);
    const avg = values.reduce((s, v) => s + v, 0) / values.length;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const half = Math.floor(values.length / 2);
    const firstHalfAvg = values.slice(0, half).reduce((s, v) => s + v, 0) / half;
    const secondHalfAvg = values.slice(half).reduce((s, v) => s + v, 0) / (values.length - half);
    const trend = secondHalfAvg > firstHalfAvg * 1.03 ? "upward" : secondHalfAvg < firstHalfAvg * 0.97 ? "downward" : "stable";
    const ciWidthAvg = pts.reduce((s, p) => s + (p.upper_80 - p.lower_80), 0) / pts.length;

    try {
      const response = await fetch("/api/v1/forecasts/narrative", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          store_id: storeId, item_id: itemId, horizon,
          forecast_avg: avg, forecast_min: min, forecast_max: max,
          trend, ci_width_avg: ciWidthAvg,
          mape: metric?.mape ?? null,
          model_name: data.forecasts[0]?.model ?? "lightgbm_global",
          override_count: overrideCount,
        }),
      });

      if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`);
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const raw = line.slice(6).trim();
          if (!raw) continue;
          let evt: { type: string; content?: string };
          try { evt = JSON.parse(raw); } catch { continue; }
          if (evt.type === "token") setNarrative((prev) => prev + (evt.content ?? ""));
          if (evt.type === "done" || evt.type === "error") break;
        }
      }
    } catch (e) {
      setNarrative("Failed to generate narrative — check that the backend is running and OPENAI_API_KEY is set.");
    } finally {
      setIsGeneratingNarrative(false);
    }
  }

  function handleSubmitOverride() {
    if (!selectedPoint || !reason) return;
    const parsed = parseFloat(overrideValue);
    if (isNaN(parsed) || parsed < 0) return;
    submitOverride.mutate(
      { item_id: itemId, store_id: storeId, override_date: selectedPoint.date, override_value: parsed, reason, notes: notes || undefined },
      { onSuccess: closePanel }
    );
  }

  const canSubmit = reason !== "" && overrideValue !== "" && !isNaN(parseFloat(overrideValue)) && parseFloat(overrideValue) >= 0 && !submitOverride.isPending;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
            Forecasts
          </h1>
          <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
            Store-item demand predictions &amp; accuracy tracking
          </p>
        </div>
        {/* Horizon selector */}
        <div className="flex gap-1 p-1 rounded-lg" style={{ background: "#0D1828", border: "1px solid #192D4A" }}>
          {HORIZONS.map((h) => (
            <button
              key={h}
              onClick={() => setHorizon(h)}
              style={{
                padding: "4px 12px", borderRadius: "6px", fontSize: "12px", fontWeight: 500,
                border: horizon === h ? "1px solid rgba(56,189,248,0.2)" : "1px solid transparent",
                cursor: "pointer", transition: "all 0.15s",
                background: horizon === h ? "#192D4A" : "transparent",
                color:      horizon === h ? "#38BDF8"  : "#5470A0",
              }}
            >
              {h}d
            </button>
          ))}
        </div>
      </div>

      {/* ── Selectors ──────────────────────────────────────────────────────── */}
      <div className="flex flex-wrap gap-4 items-end">
        <div>
          <label style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}>
            Store
          </label>
          <select
            style={{ ...inputStyle, width: "120px" }}
            value={storeId}
            onChange={(e) => setStoreId(e.target.value)}
          >
            {STORES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}>
            Item ID
          </label>
          <select
            style={{ ...inputStyle, width: "200px" }}
            value={itemId}
            onChange={(e) => setItemId(e.target.value)}
          >
            {Object.entries(ITEMS_BY_CATEGORY).map(([cat, items]) => (
              <optgroup key={cat} label={cat}>
                {items.map((id) => <option key={id} value={id}>{id}</option>)}
              </optgroup>
            ))}
          </select>
        </div>
        {isPlanner && (
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg" style={{ background: "rgba(251,191,36,0.06)", border: "1px solid rgba(251,191,36,0.2)" }}>
            <span style={{ width: "6px", height: "6px", borderRadius: "50%", background: "#FBBF24", boxShadow: "0 0 6px rgba(251,191,36,0.8)", display: "inline-block" }} />
            <span style={{ fontSize: "12px", fontWeight: 500, color: "#FCD34D" }}>
              PLANNER — click any forecast point to override
            </span>
          </div>
        )}
      </div>

      {/* ── Chart ──────────────────────────────────────────────────────────── */}
      <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
        <div className="flex items-start justify-between mb-4">
          <div>
            <p style={{ fontSize: "14px", fontWeight: 600, color: "#CDE0F2" }}>
              {storeId}
              <span style={{ color: "#3D5888", margin: "0 6px" }}>·</span>
              <span style={{ fontFamily: "JetBrains Mono", fontSize: "13px" }}>{itemId}</span>
            </p>
            <p style={{ fontSize: "11px", color: "#5470A0", marginTop: "2px" }}>
              {horizon}-day forecast · model:{" "}
              <span style={{ color: "#7090BC", fontFamily: "JetBrains Mono" }}>{modelName}</span>
              {overrideCount > 0 && (
                <span style={{ color: "#FBBF24", marginLeft: "8px" }}>
                  · {overrideCount} override{overrideCount > 1 ? "s" : ""} ●
                </span>
              )}
            </p>
          </div>
          {metric && (
            <div style={{ textAlign: "right" }}>
              <p style={{ fontSize: "11px", color: "#3D5888", marginBottom: "2px" }}>Last 30d MAPE</p>
              <p style={{ fontSize: "22px", fontWeight: 700, color: "#67E8F9", fontFamily: "JetBrains Mono", letterSpacing: "-0.02em" }}>
                {(metric.mape * 100).toFixed(2)}%
              </p>
            </div>
          )}
        </div>

        {isLoading && <div style={{ height: "320px", borderRadius: "8px", background: "#0D1828", animation: "pulse 1.5s ease-in-out infinite" }} />}
        {isError && (
          <div className="flex items-center justify-center" style={{ height: "320px" }}>
            <p style={{ color: "#F87171", fontSize: "13px" }}>Failed to load forecasts. Check store and item IDs.</p>
          </div>
        )}
        {data && data.forecasts.length > 0 && (
          <ForecastChart data={data.forecasts} overrides={overrides} onPointClick={isPlanner ? openPanel : undefined} />
        )}
        {data && data.forecasts.length === 0 && (
          <div className="flex items-center justify-center" style={{ height: "320px" }}>
            <p style={{ color: "#3D5888", fontSize: "13px" }}>No forecast data for this store-item pair.</p>
          </div>
        )}

        {/* ── AI Narrative ─────────────────────────────────────────────── */}
        {data && data.forecasts.length > 0 && (
          <div style={{ marginTop: "20px", paddingTop: "16px", borderTop: "1px solid #101E33" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "10px" }}>
              <div
                style={{
                  width: "20px", height: "20px", borderRadius: "6px", flexShrink: 0,
                  background: "linear-gradient(135deg, #0284C7, #38BDF8)",
                  display: "flex", alignItems: "center", justifyContent: "center",
                }}
              >
                <Bot size={11} color="white" />
              </div>
              <span style={{ color: "#5470A0", fontSize: "11px", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em" }}>
                AI Analysis
              </span>
              <div style={{ flex: 1 }} />
              {!isGeneratingNarrative && (
                <button
                  onClick={generateNarrative}
                  style={{
                    display: "flex", alignItems: "center", gap: "5px",
                    padding: "4px 10px", borderRadius: "6px", border: "1px solid #192D4A",
                    background: "transparent", cursor: "pointer",
                    color: "#5470A0", fontSize: "11px", fontFamily: "Outfit, sans-serif",
                    transition: "all 0.15s ease",
                  }}
                  onMouseEnter={(e) => {
                    (e.currentTarget as HTMLButtonElement).style.borderColor = "rgba(56,189,248,0.3)";
                    (e.currentTarget as HTMLButtonElement).style.color = "#38BDF8";
                  }}
                  onMouseLeave={(e) => {
                    (e.currentTarget as HTMLButtonElement).style.borderColor = "#192D4A";
                    (e.currentTarget as HTMLButtonElement).style.color = "#5470A0";
                  }}
                >
                  {narrative
                    ? <><RefreshCw size={10} /> Regenerate</>
                    : <><Bot size={10} /> Generate Summary</>
                  }
                </button>
              )}
            </div>

            {isGeneratingNarrative && !narrative && (
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <div style={{ display: "flex", gap: "3px" }}>
                  {[0, 1, 2].map((i) => (
                    <span
                      key={i}
                      style={{
                        width: "5px", height: "5px", borderRadius: "50%",
                        background: "#38BDF8", display: "inline-block",
                        animation: `pulse 1s ease-in-out ${i * 0.2}s infinite`,
                      }}
                    />
                  ))}
                </div>
                <span style={{ color: "#3D5888", fontSize: "12px" }}>Analyzing forecast…</span>
              </div>
            )}

            {(narrative || isGeneratingNarrative) && narrative && (
              <p style={{ color: "#A0B8D8", fontSize: "13px", lineHeight: 1.7, margin: 0 }}>
                {narrative}
                {isGeneratingNarrative && (
                  <span
                    style={{
                      display: "inline-block", width: "6px", height: "13px",
                      background: "#38BDF8", marginLeft: "2px", borderRadius: "1px",
                      animation: "pulse 0.8s ease-in-out infinite", verticalAlign: "text-bottom",
                    }}
                  />
                )}
              </p>
            )}

            {!narrative && !isGeneratingNarrative && (
              <p style={{ color: "#3D5888", fontSize: "12px" }}>
                Click "Generate Summary" for an AI interpretation of this forecast.
              </p>
            )}
          </div>
        )}
      </div>

      {/* ── Accuracy ───────────────────────────────────────────────────────── */}
      <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
        <div className="flex items-center justify-between mb-4">
          <p className="section-label">Accuracy Metrics</p>
          <div className="flex gap-1 p-1 rounded-lg" style={{ background: "#0D1828", border: "1px solid #192D4A" }}>
            {ACCURACY_DAYS.map((d) => (
              <button
                key={d}
                onClick={() => setAccDays(d)}
                style={{
                  padding: "3px 10px", borderRadius: "6px", fontSize: "11px", fontWeight: 500,
                  border: accDays === d ? "1px solid rgba(56,189,248,0.2)" : "1px solid transparent",
                  cursor: "pointer", transition: "all 0.15s",
                  background: accDays === d ? "#192D4A" : "transparent",
                  color:      accDays === d ? "#38BDF8"  : "#5470A0",
                }}
              >
                {d}d
              </button>
            ))}
          </div>
        </div>

        {accLoading ? (
          <div style={{ height: "80px", borderRadius: "8px", background: "#0D1828", animation: "pulse 1.5s ease-in-out infinite" }} />
        ) : metric ? (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: "MAPE",              value: `${(metric.mape * 100).toFixed(2)}%`,                           color: "#67E8F9",  highlight: true  },
              { label: "Bias",              value: `${metric.bias < 0 ? "" : "+"}${(metric.bias * 100).toFixed(2)}%`, color: metric.bias < 0 ? "#6EE7B7" : "#F87171", highlight: false },
              { label: "Interval Coverage", value: metric.interval_coverage != null ? `${(metric.interval_coverage * 100).toFixed(1)}%` : "—", color: "#A0B8D8", highlight: false },
              { label: "Samples",           value: String(metric.n_samples),                                        color: "#A0B8D8",  highlight: false },
            ].map(({ label, value, color, highlight }) => (
              <div
                key={label}
                className="rounded-lg p-4"
                style={{
                  background: highlight ? "rgba(56,189,248,0.05)" : "#0D1828",
                  border: `1px solid ${highlight ? "rgba(56,189,248,0.15)" : "#192D4A"}`,
                }}
              >
                <p className="section-label mb-2">{label}</p>
                <p style={{ fontSize: "22px", fontWeight: 700, fontFamily: "JetBrains Mono", color, letterSpacing: "-0.02em" }}>
                  {value}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p style={{ color: "#3D5888", fontSize: "13px" }}>No accuracy data for this store-item pair.</p>
        )}
      </div>

      {/* ── Override history ───────────────────────────────────────────────── */}
      {overrides.length > 0 && (
        <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
          <div className="px-5 py-4" style={{ borderBottom: "1px solid #101E33" }}>
            <p className="section-label">Override History</p>
            <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "2px" }}>
              Manual PLANNER overrides for {storeId} · {itemId}
            </p>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table className="table-dark" style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  {["Override Date", "Reason", "Model Forecast", "Override Value", "Actual", "Override MAPE", "Model MAPE", "Notes"].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {overrides.map((o) => {
                  const overrideBetter = o.override_mape != null && o.model_mape != null && o.override_mape < o.model_mape;
                  return (
                    <tr key={o.id}>
                      <td style={{ color: "#7090BC", whiteSpace: "nowrap" }}>{fmt(o.override_date)}</td>
                      <td>
                        <span style={{
                          display: "inline-flex", alignItems: "center", padding: "2px 8px",
                          borderRadius: "6px", fontSize: "11px", fontWeight: 600,
                          color: "#FCD34D", background: "rgba(251,191,36,0.08)", border: "1px solid rgba(251,191,36,0.2)",
                        }}>
                          {REASON_LABELS[o.reason] ?? o.reason}
                        </span>
                      </td>
                      <td className="td-mono" style={{ color: "#7090BC" }}>{o.model_forecast.toFixed(1)}</td>
                      <td className="td-mono" style={{ color: "#FCD34D", fontWeight: 600 }}>{o.override_value.toFixed(1)}</td>
                      <td className="td-mono" style={{ color: "#7090BC" }}>{o.actual_value != null ? o.actual_value.toFixed(1) : "—"}</td>
                      <td className="td-mono" style={{ color: overrideBetter ? "#34D399" : "#F87171", fontWeight: 600 }}>
                        {o.override_mape != null ? fmtMape(o.override_mape) : "—"}
                      </td>
                      <td className="td-mono" style={{ color: "#5470A0" }}>{fmtMape(o.model_mape)}</td>
                      <td style={{ maxWidth: "120px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", color: "#3D5888", fontSize: "12px" }}>
                        {o.notes || "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ── Override slide-over ─────────────────────────────────────────────── */}
      <SlideOver open={panelOpen} onClose={closePanel} title="Submit Forecast Override">
        {selectedPoint && (
          <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
            {/* Selected date */}
            <div style={{ padding: "16px", borderRadius: "10px", background: "rgba(56,189,248,0.06)", border: "1px solid rgba(56,189,248,0.15)" }}>
              <p className="section-label mb-1">Selected Date</p>
              <p style={{ fontSize: "18px", fontWeight: 700, color: "#67E8F9", fontFamily: "JetBrains Mono" }}>
                {fmt(selectedPoint.date)}
              </p>
            </div>

            {/* Model forecast grid */}
            <div>
              <p className="section-label mb-2">Current Model Forecast</p>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { label: "Lower 80%", value: selectedPoint.lower_80.toFixed(1),   accent: false },
                  { label: "Forecast",  value: selectedPoint.forecast.toFixed(1),    accent: true  },
                  { label: "Upper 80%", value: selectedPoint.upper_80.toFixed(1),    accent: false },
                ].map(({ label, value, accent }) => (
                  <div
                    key={label}
                    style={{
                      padding: "12px", borderRadius: "8px", textAlign: "center",
                      background: accent ? "rgba(56,189,248,0.08)" : "#0D1828",
                      border: `1px solid ${accent ? "rgba(56,189,248,0.2)" : "#192D4A"}`,
                    }}
                  >
                    <p style={{ fontSize: "10px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#3D5888", marginBottom: "4px" }}>{label}</p>
                    <p style={{ fontFamily: "JetBrains Mono", fontWeight: 600, color: accent ? "#67E8F9" : "#7090BC" }}>{value}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Last 4 weeks actuals */}
            <div>
              <p className="section-label mb-2">Last 4 Weeks — Actual Sales</p>
              {actualsLoading ? (
                <div style={{ height: "80px", borderRadius: "8px", background: "#0D1828", animation: "pulse 1.5s ease-in-out infinite" }} />
              ) : actuals.length === 0 ? (
                <p style={{ fontSize: "12px", color: "#3D5888", background: "#0D1828", borderRadius: "8px", padding: "12px" }}>
                  No historical actuals available.
                </p>
              ) : (
                <div style={{ border: "1px solid #192D4A", borderRadius: "8px", overflow: "hidden" }}>
                  <table style={{ width: "100%", borderCollapse: "collapse" }}>
                    <thead style={{ background: "#0D1828" }}>
                      <tr>
                        <th style={{ padding: "8px 12px", fontSize: "10px", fontWeight: 700, letterSpacing: "0.08em", textTransform: "uppercase", color: "#3D5888", textAlign: "left" }}>Date</th>
                        <th style={{ padding: "8px 12px", fontSize: "10px", fontWeight: 700, letterSpacing: "0.08em", textTransform: "uppercase", color: "#3D5888", textAlign: "right" }}>Actual Units</th>
                      </tr>
                    </thead>
                    <tbody>
                      {actuals.slice(0, 4).map((a) => (
                        <tr key={a.date} style={{ borderTop: "1px solid #101E33" }}>
                          <td style={{ padding: "8px 12px", color: "#7090BC", fontSize: "12px" }}>
                            {new Date(a.date).toLocaleDateString("en-US", { month: "short", day: "numeric" })}
                          </td>
                          <td style={{ padding: "8px 12px", color: "#CDE0F2", fontFamily: "JetBrains Mono", fontSize: "13px", fontWeight: 600, textAlign: "right" }}>
                            {a.actual.toFixed(1)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Override value */}
            <div>
              <label style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}>
                Override Value <span style={{ color: "#F87171" }}>*</span>
              </label>
              <input
                type="number" min="0" step="0.1"
                style={inputStyle}
                placeholder={`Model: ${selectedPoint.forecast.toFixed(1)}`}
                value={overrideValue}
                onChange={(e) => setOverrideValue(e.target.value)}
              />
            </div>

            {/* Reason */}
            <div>
              <label style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}>
                Reason <span style={{ color: "#F87171" }}>*</span>
              </label>
              <select style={inputStyle} value={reason} onChange={(e) => setReason(e.target.value)}>
                <option value="">Select a reason…</option>
                {REASON_OPTIONS.map(({ value, label }) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </div>

            {/* Notes */}
            <div>
              <label style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}>
                Notes (optional)
              </label>
              <textarea
                style={{ ...inputStyle, resize: "none" }}
                rows={3}
                placeholder="Explain your override for the audit trail…"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>

            {/* ── AI Override Advisor ─────────────────────────────────── */}
            <div
              style={{
                padding: "14px", borderRadius: "10px",
                background: "rgba(56,189,248,0.03)", border: "1px solid #192D4A",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: advisorResult || isLoadingAdvisor ? "10px" : "6px" }}>
                <div
                  style={{
                    width: "18px", height: "18px", borderRadius: "5px", flexShrink: 0,
                    background: "linear-gradient(135deg, #0284C7, #38BDF8)",
                    display: "flex", alignItems: "center", justifyContent: "center",
                  }}
                >
                  <Bot size={10} color="white" />
                </div>
                <span style={{ color: "#5470A0", fontSize: "11px", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em", flex: 1 }}>
                  AI Override Advisor
                </span>
                {!isLoadingAdvisor && !advisorResult && (
                  <button
                    onClick={getAdvisorAdvice}
                    disabled={!overrideValue || !reason || isNaN(parseFloat(overrideValue))}
                    style={{
                      padding: "3px 10px", borderRadius: "6px", fontSize: "11px",
                      border: "1px solid rgba(56,189,248,0.25)", background: "transparent",
                      color: (!overrideValue || !reason) ? "#3D5888" : "#38BDF8",
                      cursor: (!overrideValue || !reason) ? "not-allowed" : "pointer",
                      fontFamily: "Outfit, sans-serif", transition: "all 0.15s",
                    }}
                  >
                    Analyze
                  </button>
                )}
                {isLoadingAdvisor && (
                  <span style={{ color: "#38BDF8", fontSize: "11px" }}>Analyzing…</span>
                )}
              </div>

              {!advisorResult && !isLoadingAdvisor && (
                <p style={{ fontSize: "11px", color: "#3D5888", margin: 0 }}>
                  {(!overrideValue || !reason)
                    ? "Fill in the override value and reason above to enable AI analysis."
                    : "Click Analyze for a recommendation based on historical overrides in this region."}
                </p>
              )}

              {isLoadingAdvisor && (
                <div style={{ display: "flex", gap: "4px", alignItems: "center" }}>
                  {[0, 1, 2].map((i) => (
                    <span key={i} style={{ width: "4px", height: "4px", borderRadius: "50%", background: "#38BDF8", display: "inline-block", animation: `pulse 1s ease-in-out ${i * 0.2}s infinite` }} />
                  ))}
                </div>
              )}

              {advisorResult && (() => {
                const cColor = advisorResult.confidence === "HIGH" ? "#34D399" : advisorResult.confidence === "MEDIUM" ? "#FBBF24" : "#F87171";
                const cBg    = advisorResult.confidence === "HIGH" ? "rgba(52,211,153,0.1)" : advisorResult.confidence === "MEDIUM" ? "rgba(251,191,36,0.1)" : "rgba(248,113,113,0.1)";
                return (
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "8px" }}>
                      <span style={{ padding: "2px 8px", borderRadius: "4px", fontSize: "10px", fontWeight: 700, letterSpacing: "0.06em", background: cBg, color: cColor, border: `1px solid ${cColor}40`, flexShrink: 0 }}>
                        {advisorResult.confidence}
                      </span>
                      {advisorResult.sample_count > 0 && (
                        <span style={{ fontSize: "11px", color: "#5470A0" }}>
                          {advisorResult.sample_count} similar override{advisorResult.sample_count !== 1 ? "s" : ""}
                          {advisorResult.avg_lift_pct != null && ` · avg ${advisorResult.avg_lift_pct > 0 ? "+" : ""}${advisorResult.avg_lift_pct.toFixed(1)}% lift`}
                          {advisorResult.percentile != null && ` · ${advisorResult.percentile.toFixed(0)}th pct`}
                        </span>
                      )}
                    </div>
                    <p style={{ color: "#A0B8D8", fontSize: "12px", lineHeight: 1.65, margin: 0 }}>
                      {advisorResult.recommendation}
                    </p>
                    <button
                      onClick={getAdvisorAdvice}
                      style={{ marginTop: "8px", padding: "2px 8px", borderRadius: "4px", fontSize: "10px", border: "1px solid #192D4A", background: "transparent", color: "#5470A0", cursor: "pointer", fontFamily: "Outfit, sans-serif" }}
                    >
                      Reanalyze
                    </button>
                  </div>
                );
              })()}
            </div>

            {submitOverride.isError && (
              <p style={{ color: "#F87171", fontSize: "12px" }}>Override failed — check your inputs and try again.</p>
            )}

            <div style={{ borderTop: "1px solid #101E33", paddingTop: "16px" }}>
              <p style={{ fontSize: "12px", color: "#3D5888", marginBottom: "12px" }}>
                This override replaces the model forecast and is tagged for priority retraining.
              </p>
              <button
                onClick={handleSubmitOverride}
                disabled={!canSubmit}
                style={{
                  width: "100%", padding: "10px", borderRadius: "8px", border: "none",
                  background: canSubmit ? "linear-gradient(135deg, #B45309, #FBBF24)" : "#213557",
                  color: canSubmit ? "white" : "#5470A0",
                  fontSize: "14px", fontWeight: 600, fontFamily: "Outfit, sans-serif",
                  cursor: canSubmit ? "pointer" : "not-allowed",
                  boxShadow: canSubmit ? "0 0 16px rgba(251,191,36,0.25)" : "none",
                }}
              >
                {submitOverride.isPending ? "Submitting…" : "Submit Override →"}
              </button>
            </div>
          </div>
        )}
      </SlideOver>
    </div>
  );
}
