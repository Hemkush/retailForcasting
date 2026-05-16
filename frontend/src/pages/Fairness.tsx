import { useState } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { useFairness, type FairnessPeriod } from "../hooks/useFairness";

const PERIODS: FairnessPeriod[] = ["7d", "14d", "30d", "60d", "90d"];

const RATING_CONFIG = {
  EXCELLENT: { color: "#34D399", bg: "rgba(52,211,153,0.08)",  border: "rgba(52,211,153,0.25)",  label: "Excellent" },
  GOOD:      { color: "#38BDF8", bg: "rgba(56,189,248,0.08)",  border: "rgba(56,189,248,0.25)",  label: "Good" },
  FAIR:      { color: "#FCD34D", bg: "rgba(251,191,36,0.08)",  border: "rgba(251,191,36,0.25)",  label: "Fair" },
  POOR:      { color: "#F87171", bg: "rgba(239,68,68,0.08)",   border: "rgba(239,68,68,0.25)",   label: "Poor" },
  UNKNOWN:   { color: "#5470A0", bg: "rgba(84,112,160,0.08)",  border: "rgba(84,112,160,0.25)",  label: "No Data" },
} as const;

const ALERT_CONFIG = {
  OK:       { color: "#34D399", label: "No issues" },
  WARNING:  { color: "#FCD34D", label: "Warning" },
  CRITICAL: { color: "#F87171", label: "Critical" },
} as const;

const CATEGORY_COLORS: Record<string, string> = {
  FOODS:     "#38BDF8",
  HOBBIES:   "#A5B4FC",
  HOUSEHOLD: "#6EE7B7",
};

function fmt(v: number) {
  return `${(v * 100).toFixed(2)}%`;
}

function ScoreBadge({ score }: { score: number | null }) {
  if (score == null) return <span style={{ color: "#3D5888" }}>—</span>;
  const color = score >= 2.0 ? "#F87171" : score >= 1.5 ? "#FCD34D" : score >= 1.2 ? "#38BDF8" : "#34D399";
  return (
    <span style={{ color, fontFamily: "JetBrains Mono, monospace", fontWeight: 700 }}>
      {score.toFixed(3)}
    </span>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function BarTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  const isOutlier = payload[0]?.payload?.outlier;
  return (
    <div style={{ background: "#0D1828", border: "1px solid #213557", borderRadius: "8px", padding: "10px 14px" }}>
      <p style={{ color: "#A0B8D8", fontSize: "12px", marginBottom: "4px" }}>{label}</p>
      <p style={{ color: isOutlier ? "#F87171" : "#67E8F9", fontFamily: "JetBrains Mono, monospace", fontSize: "13px" }}>
        {fmt(payload[0].value)}
        {isOutlier && <span style={{ marginLeft: "8px", fontSize: "10px", color: "#F87171" }}>OUTLIER</span>}
      </p>
    </div>
  );
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function LineTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: "#0D1828", border: "1px solid #213557", borderRadius: "8px", padding: "10px 14px" }}>
      <p style={{ color: "#A0B8D8", fontSize: "11px", marginBottom: "6px" }}>Week of {label}</p>
      {payload.map((p: { name: string; value: unknown; color: string }) => {
        const v = typeof p.value === "number" ? p.value : null;
        const display = v == null ? "—" : p.name === "fairness_score" ? v.toFixed(3) : fmt(v);
        return (
          <p key={p.name} style={{ color: p.color, fontFamily: "JetBrains Mono, monospace", fontSize: "12px" }}>
            {p.name}: {display}
          </p>
        );
      })}
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div
      className="flex items-center justify-center rounded-xl"
      style={{ height: "180px", background: "#0D1828", border: "1px dashed #192D4A" }}
    >
      <p style={{ color: "#3D5888", fontSize: "13px" }}>{message}</p>
    </div>
  );
}

function SkeletonBlock({ height = 180 }: { height?: number }) {
  return (
    <div
      className="rounded-xl"
      style={{ height, background: "#0A1221", border: "1px solid #192D4A", animation: "pulse 1.5s ease-in-out infinite" }}
    />
  );
}

export default function Fairness() {
  const [period, setPeriod] = useState<FairnessPeriod>("30d");
  const { data, isLoading } = useFairness(period);

  const rating = data?.overall_rating ?? "UNKNOWN";
  const ratingCfg = RATING_CONFIG[rating];

  // Build store chart data
  const storeData = data
    ? Object.entries(data.store_fairness.mape_by_store)
        .map(([store, mape]) => ({
          store,
          mape,
          outlier: data.store_fairness.outlier_stores.includes(store),
        }))
        .sort((a, b) => b.mape - a.mape)
    : [];

  // Build category chart data
  const categoryData = data
    ? Object.entries(data.category_fairness.mape_by_category).map(([cat, mape]) => ({
        category: cat,
        mape,
      }))
    : [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Header ─────────────────────────────────────────────────────────── */}
      <div className="flex items-start justify-between">
        <div>
          <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
            Fairness & Bias Monitoring
          </h1>
          <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
            Per-store and per-category MAPE disparity · Responsible AI compliance
          </p>
        </div>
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
                color: period === p ? "#38BDF8" : "#5470A0",
                boxShadow: period === p ? "0 0 0 1px rgba(56,189,248,0.2)" : "none",
                fontFamily: "Outfit, sans-serif",
              }}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {/* ── Overall rating + summary KPIs ───────────────────────────────────── */}
      {isLoading ? (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => <SkeletonBlock key={i} height={110} />)}
        </div>
      ) : (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">

          {/* Overall rating */}
          <div
            className="rounded-xl p-5 col-span-2 lg:col-span-1"
            style={{ background: ratingCfg.bg, border: `1px solid ${ratingCfg.border}` }}
          >
            <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: ratingCfg.color, marginBottom: "8px" }}>
              Overall Fairness
            </p>
            <p style={{ fontSize: "28px", fontWeight: 800, color: ratingCfg.color, letterSpacing: "-0.02em", lineHeight: 1 }}>
              {ratingCfg.label}
            </p>
            <p style={{ fontSize: "11px", color: "#5470A0", marginTop: "6px" }}>
              {data?.total_decisions_analyzed ?? 0} decisions analyzed
            </p>
          </div>

          {/* Store fairness score */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
            <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#5470A0", marginBottom: "8px" }}>
              Store Fairness Score
            </p>
            <p style={{ fontSize: "28px", lineHeight: 1, marginBottom: "6px" }}>
              <ScoreBadge score={data?.store_fairness.fairness_score ?? null} />
            </p>
            <p style={{ fontSize: "11px", color: "#3D5888" }}>
              max ÷ mean MAPE · ideal = 1.0
            </p>
            {data?.store_fairness.alert_level && data.store_fairness.alert_level !== "OK" && (
              <p style={{ fontSize: "10px", color: ALERT_CONFIG[data.store_fairness.alert_level].color, marginTop: "4px", fontWeight: 600 }}>
                ▲ {ALERT_CONFIG[data.store_fairness.alert_level].label}
              </p>
            )}
          </div>

          {/* Category fairness score */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
            <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#5470A0", marginBottom: "8px" }}>
              Category Fairness Score
            </p>
            <p style={{ fontSize: "28px", lineHeight: 1, marginBottom: "6px" }}>
              <ScoreBadge score={data?.category_fairness.fairness_score ?? null} />
            </p>
            <p style={{ fontSize: "11px", color: "#3D5888" }}>
              {data?.category_fairness.max_disparity_pct != null
                ? `${data.category_fairness.max_disparity_pct.toFixed(1)}% gap between best & worst`
                : "No category data"}
            </p>
          </div>

          {/* Outlier stores */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
            <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#5470A0", marginBottom: "8px" }}>
              Outlier Stores
            </p>
            {data?.store_fairness.outlier_stores.length ? (
              <>
                <p style={{ fontSize: "28px", fontWeight: 700, color: "#F87171", fontFamily: "JetBrains Mono, monospace", lineHeight: 1, marginBottom: "6px" }}>
                  {data.store_fairness.outlier_stores.length}
                </p>
                <p style={{ fontSize: "11px", color: "#F87171" }}>
                  {data.store_fairness.outlier_stores.join(", ")}
                </p>
              </>
            ) : (
              <>
                <p style={{ fontSize: "28px", fontWeight: 700, color: "#34D399", fontFamily: "JetBrains Mono, monospace", lineHeight: 1, marginBottom: "6px" }}>
                  0
                </p>
                <p style={{ fontSize: "11px", color: "#3D5888" }}>No outliers detected</p>
              </>
            )}
          </div>
        </div>
      )}

      {/* ── Charts row ─────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">

        {/* Per-store MAPE bar chart */}
        <div
          className="lg:col-span-2 rounded-xl p-5"
          style={{ background: "#0A1221", border: "1px solid #192D4A" }}
        >
          <div className="flex items-start justify-between mb-4">
            <div>
              <p className="section-label mb-1">MAPE by Store</p>
              <p style={{ fontSize: "11px", color: "#3D5888" }}>
                Red bars = outliers (MAPE &gt; mean + 1.5σ) — model underperforms these stores
              </p>
            </div>
            {data?.store_fairness.mean_mape != null && (
              <div style={{ textAlign: "right", flexShrink: 0 }}>
                <p style={{ fontSize: "10px", color: "#3D5888" }}>Mean MAPE</p>
                <p style={{ fontSize: "14px", fontWeight: 700, color: "#67E8F9", fontFamily: "JetBrains Mono, monospace" }}>
                  {fmt(data.store_fairness.mean_mape)}
                </p>
              </div>
            )}
          </div>
          {isLoading ? (
            <SkeletonBlock height={220} />
          ) : storeData.length === 0 ? (
            <EmptyState message="No store data for this period — run the monitoring agent to generate MAPE records" />
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={storeData} margin={{ top: 4, right: 8, left: -16, bottom: 20 }}>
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
                  tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                  tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip content={<BarTooltip />} />
                {/* Mean MAPE reference line drawn as a semi-transparent bar overlay */}
                <Bar dataKey="mape" radius={[3, 3, 0, 0]}>
                  {storeData.map((entry, i) => (
                    <Cell
                      key={i}
                      fill={
                        entry.outlier
                          ? "rgba(239,68,68,0.75)"
                          : entry.mape > (data?.store_fairness.mean_mape ?? 0)
                          ? "rgba(251,191,36,0.65)"
                          : "rgba(56,189,248,0.6)"
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Category breakdown */}
        <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
          <p className="section-label mb-1">MAPE by Category</p>
          <p style={{ fontSize: "11px", color: "#3D5888", marginBottom: "20px" }}>
            FOODS · HOBBIES · HOUSEHOLD
          </p>

          {isLoading ? (
            <SkeletonBlock height={160} />
          ) : categoryData.length === 0 ? (
            <EmptyState message="No category data — item_id needed in agent decisions" />
          ) : (
            <>
              {/* Bar chart for categories */}
              <ResponsiveContainer width="100%" height={140}>
                <BarChart data={categoryData} margin={{ top: 4, right: 8, left: -16, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
                  <XAxis
                    dataKey="category"
                    tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                    axisLine={{ stroke: "#192D4A" }}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                    tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip content={<BarTooltip />} />
                  <Bar dataKey="mape" radius={[3, 3, 0, 0]}>
                    {categoryData.map((entry) => (
                      <Cell
                        key={entry.category}
                        fill={CATEGORY_COLORS[entry.category] ?? "#5470A0"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>

              {/* Category detail rows */}
              <div style={{ marginTop: "16px", display: "flex", flexDirection: "column", gap: "10px" }}>
                {categoryData.map(({ category, mape }) => {
                  const color = CATEGORY_COLORS[category] ?? "#5470A0";
                  const isWorst = category === data?.category_fairness.max_category;
                  const isBest = category === data?.category_fairness.min_category;
                  return (
                    <div key={category} className="flex items-center gap-3">
                      <span
                        style={{
                          width: "8px",
                          height: "8px",
                          borderRadius: "50%",
                          background: color,
                          flexShrink: 0,
                        }}
                      />
                      <span style={{ fontSize: "12px", color: "#7090BC", width: "80px", fontFamily: "JetBrains Mono, monospace", flexShrink: 0 }}>
                        {category}
                      </span>
                      <div className="flex-1 rounded-full h-1.5" style={{ background: "#101E33" }}>
                        <div
                          className="h-1.5 rounded-full"
                          style={{
                            width: `${Math.min(mape * 400, 100)}%`,
                            background: color,
                            boxShadow: `0 0 4px ${color}60`,
                          }}
                        />
                      </div>
                      <span style={{ fontSize: "12px", fontFamily: "JetBrains Mono, monospace", color: "#CDE0F2", width: "44px", textAlign: "right", flexShrink: 0 }}>
                        {fmt(mape)}
                      </span>
                      {isWorst && <span style={{ fontSize: "9px", color: "#F87171", fontWeight: 700 }}>▲</span>}
                      {isBest && <span style={{ fontSize: "9px", color: "#34D399", fontWeight: 700 }}>▼</span>}
                    </div>
                  );
                })}
              </div>
            </>
          )}

          {data?.category_fairness.max_disparity_pct != null && (
            <div
              style={{
                marginTop: "16px",
                padding: "10px 12px",
                borderRadius: "8px",
                background: "#080F1B",
                border: "1px solid #192D4A",
              }}
            >
              <p style={{ fontSize: "11px", color: "#5470A0" }}>
                Max disparity:{" "}
                <span style={{ color: data.category_fairness.max_disparity_pct > 30 ? "#FCD34D" : "#67E8F9", fontWeight: 600 }}>
                  {data.category_fairness.max_disparity_pct.toFixed(1)}%
                </span>{" "}
                between {data.category_fairness.min_category} and {data.category_fairness.max_category}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* ── Temporal fairness trend ─────────────────────────────────────────── */}
      <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
        <p className="section-label mb-1">Fairness Score Over Time</p>
        <p style={{ fontSize: "11px", color: "#3D5888", marginBottom: "16px" }}>
          Weekly fairness score (max ÷ mean MAPE) — lower is better · 1.0 = perfect equity
        </p>
        {isLoading ? (
          <SkeletonBlock height={160} />
        ) : !data?.temporal_fairness.length ? (
          <EmptyState message="Not enough historical data to show trend" />
        ) : (
          <ResponsiveContainer width="100%" height={160}>
            <LineChart data={data.temporal_fairness} margin={{ top: 4, right: 8, left: -16, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
              <XAxis
                dataKey="week"
                tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                axisLine={{ stroke: "#192D4A" }}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(v) => v.toFixed(2)}
                tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip content={<LineTooltip />} />
              <Line
                type="monotone"
                dataKey="fairness_score"
                name="fairness_score"
                stroke="#A5B4FC"
                strokeWidth={2}
                dot={{ fill: "#A5B4FC", r: 3 }}
                activeDot={{ r: 5, fill: "#A5B4FC" }}
              />
              <Line
                type="monotone"
                dataKey="mean_mape"
                name="mean_mape"
                stroke="#38BDF8"
                strokeWidth={1.5}
                strokeDasharray="4 4"
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* ── Store detail table ──────────────────────────────────────────────── */}
      {!isLoading && storeData.length > 0 && (
        <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
          <div className="flex items-center justify-between px-5 py-4" style={{ borderBottom: "1px solid #101E33" }}>
            <p className="section-label">Store-Level MAPE Detail</p>
            <span style={{ fontSize: "11px", color: "#3D5888", fontFamily: "JetBrains Mono" }}>
              {storeData.length} stores · threshold {data?.store_fairness.outlier_threshold != null ? fmt(data.store_fairness.outlier_threshold) : "—"}
            </span>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table className="table-dark" style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  {["Store", "MAPE", "vs Mean", "Status"].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {storeData.map(({ store, mape, outlier }) => {
                  const meanMape = data?.store_fairness.mean_mape ?? 0;
                  const diff = meanMape > 0 ? ((mape - meanMape) / meanMape) * 100 : 0;
                  const above = diff > 0;
                  return (
                    <tr key={store} style={{ background: outlier ? "rgba(239,68,68,0.04)" : "transparent" }}>
                      <td className="td-mono" style={{ color: outlier ? "#FCA5A5" : "#A0B8D8" }}>
                        {store}
                      </td>
                      <td className="td-mono" style={{ color: outlier ? "#F87171" : "#67E8F9", fontWeight: outlier ? 700 : 400 }}>
                        {fmt(mape)}
                      </td>
                      <td className="td-mono" style={{ color: above ? "#FCD34D" : "#34D399" }}>
                        {above ? "+" : ""}{diff.toFixed(1)}%
                      </td>
                      <td>
                        {outlier ? (
                          <span
                            style={{
                              display: "inline-block",
                              fontSize: "10px",
                              fontWeight: 700,
                              padding: "2px 8px",
                              borderRadius: "5px",
                              background: "rgba(239,68,68,0.1)",
                              border: "1px solid rgba(239,68,68,0.25)",
                              color: "#F87171",
                            }}
                          >
                            OUTLIER
                          </span>
                        ) : (
                          <span
                            style={{
                              display: "inline-block",
                              fontSize: "10px",
                              fontWeight: 600,
                              padding: "2px 8px",
                              borderRadius: "5px",
                              background: "rgba(52,211,153,0.08)",
                              border: "1px solid rgba(52,211,153,0.2)",
                              color: "#34D399",
                            }}
                          >
                            OK
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ── Responsible AI methodology ──────────────────────────────────────── */}
      <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
        <p className="section-label mb-4">Responsible AI — Methodology & Ethical Commitments</p>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <div>
              <p style={{ fontSize: "12px", fontWeight: 700, color: "#A5B4FC", marginBottom: "4px" }}>
                What is measured
              </p>
              <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.65 }}>
                Per-store and per-category MAPE disparity — whether the model achieves
                similar forecast accuracy across all 10 M5 stores (CA_1–WI_3) and all
                three product categories (FOODS, HOBBIES, HOUSEHOLD).
              </p>
            </div>
            <div>
              <p style={{ fontSize: "12px", fontWeight: 700, color: "#A5B4FC", marginBottom: "4px" }}>
                Fairness score formula
              </p>
              <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.65 }}>
                <span style={{ fontFamily: "JetBrains Mono, monospace", color: "#67E8F9" }}>
                  fairness_score = max_group_mape ÷ mean_group_mape
                </span>
                <br />
                1.0 = perfect equity. Values above 1.5 trigger a WARNING;
                above 2.0 trigger CRITICAL — signalling potential model bias.
              </p>
            </div>
            <div>
              <p style={{ fontSize: "12px", fontWeight: 700, color: "#A5B4FC", marginBottom: "4px" }}>
                Outlier detection
              </p>
              <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.65 }}>
                Stores with MAPE &gt; mean + 1.5σ are flagged. These stores receive
                targeted attention in the next retraining cycle.
              </p>
            </div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <div>
              <p style={{ fontSize: "12px", fontWeight: 700, color: "#6EE7B7", marginBottom: "4px" }}>
                Data privacy
              </p>
              <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.65 }}>
                The M5 Forecasting Dataset contains no personally identifiable
                information (PII). All data is anonymised Walmart sales volume
                published by Kaggle for the M5 competition.
              </p>
            </div>
            <div>
              <p style={{ fontSize: "12px", fontWeight: 700, color: "#6EE7B7", marginBottom: "4px" }}>
                Transparency & audit
              </p>
              <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.65 }}>
                Every agent decision is stored in the <code style={{ color: "#67E8F9", fontFamily: "JetBrains Mono, monospace" }}>agent_decisions</code> table
                with MAPE before/after, root cause, and rationale. Rows are never
                deleted — the table is a permanent audit log.
              </p>
            </div>
            <div>
              <p style={{ fontSize: "12px", fontWeight: 700, color: "#6EE7B7", marginBottom: "4px" }}>
                Mitigation strategy
              </p>
              <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.65 }}>
                Equal representation is enforced in training data — all 10 stores
                and all 3 categories are included. When outliers are detected here,
                the MonitoringNode increases sample weighting for underperforming
                stores in the next LightGBM training run.
              </p>
            </div>
          </div>
        </div>

        {/* Score interpretation legend */}
        <div
          style={{
            marginTop: "20px",
            padding: "16px",
            borderRadius: "10px",
            background: "#080F1B",
            border: "1px solid #192D4A",
            display: "flex",
            gap: "24px",
            flexWrap: "wrap",
          }}
        >
          <p style={{ fontSize: "11px", fontWeight: 700, color: "#3D5888", alignSelf: "center", flexShrink: 0 }}>
            Score guide:
          </p>
          {[
            { range: "< 1.2", label: "Excellent", color: "#34D399" },
            { range: "1.2 – 1.5", label: "Good", color: "#38BDF8" },
            { range: "1.5 – 2.0", label: "Fair — monitor", color: "#FCD34D" },
            { range: "> 2.0", label: "Poor — investigate", color: "#F87171" },
          ].map(({ range, label, color }) => (
            <div key={range} className="flex items-center gap-2">
              <span style={{ width: "8px", height: "8px", borderRadius: "50%", background: color, flexShrink: 0, display: "inline-block" }} />
              <span style={{ fontSize: "11px", fontFamily: "JetBrains Mono, monospace", color: "#5470A0" }}>{range}</span>
              <span style={{ fontSize: "11px", color }}>→ {label}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
