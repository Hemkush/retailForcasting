import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Badge from "../components/ui/Badge";
import { useModelRegistry, useRollbackModel } from "../hooks/useModels";
import { useModelBenchmark } from "../hooks/useModelBenchmark";
import type { ModelRegistryEntry } from "../types/api";

function DarkBarTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: "#0D1828", border: "1px solid #213557", borderRadius: "8px", padding: "10px 12px", fontFamily: "JetBrains Mono, monospace", fontSize: "11px" }}>
      <p style={{ color: "#A0B8D8", fontFamily: "Outfit", fontSize: "12px", marginBottom: "4px" }}>{label}</p>
      <p style={{ color: "#67E8F9" }}>MAPE: <span style={{ fontWeight: 600 }}>{payload[0].value}%</span></p>
    </div>
  );
}

function RollbackModal({ target, onClose }: { target: ModelRegistryEntry; onClose: () => void }) {
  const [reason, setReason] = useState("");
  const rollback = useRollbackModel(target.model_name);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      style={{ background: "rgba(6,11,23,0.8)", backdropFilter: "blur(4px)" }}
    >
      <div
        className="w-full max-w-md mx-4 rounded-xl p-6"
        style={{ background: "#0A1221", border: "1px solid #192D4A", boxShadow: "0 24px 60px rgba(0,0,0,0.7)" }}
      >
        <h3 style={{ color: "#EBF4FF", fontWeight: 700, fontSize: "15px", marginBottom: "4px" }}>
          Rollback {target.model_name} → {target.version}
        </h3>
        <p style={{ color: "#5470A0", fontSize: "13px", marginBottom: "16px" }}>
          The current champion will be demoted. This promotes{" "}
          <span style={{ color: "#A0B8D8", fontWeight: 600 }}>{target.model_name} {target.version}</span>{" "}
          (MAPE {(target.mape * 100).toFixed(2)}%) to champion.
        </p>
        <label style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}>
          Reason <span style={{ color: "#F87171" }}>*</span>
        </label>
        <textarea
          style={{
            width: "100%", padding: "9px 12px", borderRadius: "8px",
            border: "1px solid #192D4A", background: "#0D1828",
            color: "#CDE0F2", fontSize: "13px", fontFamily: "Outfit, sans-serif",
            resize: "none", boxSizing: "border-box",
          }}
          rows={3}
          placeholder="Explain why you are rolling back…"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
        {rollback.isError && (
          <p style={{ color: "#F87171", fontSize: "12px", marginTop: "8px" }}>
            Rollback failed. No previous version may exist for this model.
          </p>
        )}
        <div className="flex gap-3 mt-4">
          <button
            disabled={!reason.trim() || rollback.isPending}
            onClick={() => rollback.mutate(reason, { onSuccess: onClose })}
            style={{
              flex: 1, padding: "9px", borderRadius: "8px", border: "none",
              background: !reason.trim() || rollback.isPending ? "#213557" : "linear-gradient(135deg, #0284C7, #38BDF8)",
              color: "white", fontSize: "13px", fontWeight: 600, cursor: !reason.trim() || rollback.isPending ? "not-allowed" : "pointer",
            }}
          >
            {rollback.isPending ? "Rolling back…" : "Confirm Rollback"}
          </button>
          <button
            onClick={onClose}
            style={{
              flex: 1, padding: "9px", borderRadius: "8px", background: "transparent",
              border: "1px solid #192D4A", color: "#7090BC", fontSize: "13px", cursor: "pointer",
            }}
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}

function pct(v: number) { return `${(v * 100).toFixed(1)}%`; }

function BaselineTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number; name: string }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: "#0D1828", border: "1px solid #213557", borderRadius: "8px", padding: "10px 12px", fontFamily: "JetBrains Mono, monospace", fontSize: "11px" }}>
      <p style={{ color: "#A0B8D8", fontFamily: "Outfit", fontSize: "12px", marginBottom: "6px" }}>{label}</p>
      {payload.map((p) => (
        <p key={p.name} style={{ color: "#67E8F9", marginBottom: "2px" }}>
          {p.name}: <span style={{ fontWeight: 600 }}>{(p.value * 100).toFixed(1)}%</span>
        </p>
      ))}
    </div>
  );
}

export default function Models() {
  const { data, isLoading } = useModelRegistry();
  const { data: bench } = useModelBenchmark();
  const models = data?.models ?? [];
  const [rollbackTarget, setRollbackTarget] = useState<ModelRegistryEntry | null>(null);

  const chartData = models.map((m) => ({
    label: `${m.model_name} ${m.version}`,
    mape:  parseFloat((m.mape * 100).toFixed(2)),
    is_champion: m.is_champion,
  }));

  const champion = models.find((m) => m.is_champion);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>

      {/* ── Title ──────────────────────────────────────────────────────────── */}
      <div>
        <h1 style={{ color: "#EBF4FF", fontSize: "20px", fontWeight: 700, margin: 0, letterSpacing: "-0.02em" }}>
          Model Registry
        </h1>
        <p style={{ color: "#3D5888", fontSize: "12px", marginTop: "2px" }}>
          Champion performance &amp; version history
        </p>
      </div>

      {/* ── Champion banner ─────────────────────────────────────────────────── */}
      {champion && (
        <div
          className="rounded-xl p-5"
          style={{
            background: "linear-gradient(135deg, rgba(56,189,248,0.06) 0%, rgba(129,140,248,0.04) 100%)",
            border: "1px solid rgba(56,189,248,0.2)",
            boxShadow: "0 0 0 1px rgba(56,189,248,0.06) inset",
          }}
        >
          <div className="flex flex-wrap gap-6 items-start">
            <div>
              <p className="section-label mb-1">Current Champion</p>
              <p style={{ color: "#67E8F9", fontSize: "18px", fontWeight: 700, letterSpacing: "-0.02em" }}>
                {champion.model_name}{" "}
                <span style={{ fontFamily: "JetBrains Mono", fontSize: "14px", fontWeight: 500, color: "#38BDF8" }}>
                  {champion.version}
                </span>
              </p>
            </div>
            <div className="grid grid-cols-3 gap-6 flex-1" style={{ minWidth: "260px" }}>
              {[
                { label: "MAPE",     value: `${(champion.mape * 100).toFixed(2)}%`              },
                { label: "RMSE",     value: champion.rmse.toFixed(3)                             },
                { label: "Coverage", value: `${(champion.interval_coverage * 100).toFixed(1)}%` },
              ].map(({ label, value }) => (
                <div key={label}>
                  <p className="section-label mb-1">{label}</p>
                  <p style={{ color: "#67E8F9", fontSize: "20px", fontWeight: 700, fontFamily: "JetBrains Mono", letterSpacing: "-0.02em" }}>
                    {value}
                  </p>
                </div>
              ))}
            </div>
            {champion.promoted_at && (
              <p style={{ alignSelf: "flex-end", fontSize: "11px", color: "#3D5888", fontFamily: "JetBrains Mono" }}>
                Promoted {new Date(champion.promoted_at).toLocaleDateString()}
              </p>
            )}
          </div>
        </div>
      )}

      {/* ── MAPE chart ─────────────────────────────────────────────────────── */}
      {chartData.length > 0 && (
        <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
          <p className="section-label mb-1">MAPE Comparison</p>
          <p style={{ color: "#3D5888", fontSize: "11px", marginBottom: "16px" }}>
            Champion highlighted — lower is better
          </p>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={chartData} margin={{ top: 4, right: 8, left: -12, bottom: 36 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
              <XAxis
                dataKey="label"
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
                {chartData.map((entry, i) => (
                  <Cell
                    key={i}
                    fill={entry.is_champion ? "rgba(56,189,248,0.7)" : "rgba(56,189,248,0.25)"}
                    style={{ filter: entry.is_champion ? "drop-shadow(0 0 6px rgba(56,189,248,0.5))" : "none" }}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* ── Registry table ─────────────────────────────────────────────────── */}
      <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
        <div className="px-5 py-4" style={{ borderBottom: "1px solid #101E33" }}>
          <p className="section-label">All Versions</p>
        </div>
        {isLoading ? (
          <div style={{ padding: "20px", display: "flex", flexDirection: "column", gap: "8px" }}>
            {[...Array(4)].map((_, i) => (
              <div key={i} style={{ height: "40px", borderRadius: "8px", background: "#0D1828", animation: "pulse 1.5s ease-in-out infinite" }} />
            ))}
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="table-dark" style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  {["Model", "Version", "Status", "MAPE", "RMSE", "Coverage", "Mode", "Promoted", "MLflow Run", ""].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {models.length === 0 ? (
                  <tr>
                    <td colSpan={10} style={{ padding: "40px", textAlign: "center", color: "#3D5888", fontSize: "13px" }}>
                      No models registered yet.
                    </td>
                  </tr>
                ) : (
                  models.map((m) => (
                    <tr
                      key={m.id}
                      style={{ background: m.is_champion ? "rgba(56,189,248,0.03)" : "transparent" }}
                    >
                      <td className="td-primary">{m.model_name}</td>
                      <td className="td-mono" style={{ color: "#5470A0" }}>{m.version}</td>
                      <td>
                        {m.is_champion
                          ? <Badge severity="INFO" label="Champion" />
                          : <span style={{ fontSize: "11px", color: "#3D5888" }}>Challenger</span>
                        }
                      </td>
                      <td style={{ fontFamily: "JetBrains Mono", fontSize: "13px", fontWeight: 600, color: "#67E8F9" }}>
                        {(m.mape * 100).toFixed(2)}%
                      </td>
                      <td className="td-mono" style={{ color: "#7090BC" }}>{m.rmse.toFixed(3)}</td>
                      <td>
                        <span className="td-mono" style={{ color: m.interval_coverage >= 0.78 ? "#34D399" : "#F87171" }}>
                          {(m.interval_coverage * 100).toFixed(1)}%
                        </span>
                      </td>
                      <td style={{ fontSize: "11px", color: "#5470A0" }}>{m.training_mode}</td>
                      <td className="td-mono" style={{ color: "#5470A0", whiteSpace: "nowrap" }}>
                        {m.promoted_at ? new Date(m.promoted_at).toLocaleDateString() : "—"}
                      </td>
                      <td className="td-mono" style={{ color: "#3D5888", maxWidth: "80px", overflow: "hidden", textOverflow: "ellipsis" }}>
                        {m.run_id || "—"}
                      </td>
                      <td>
                        {!m.is_champion && (
                          <button
                            onClick={() => setRollbackTarget(m)}
                            style={{
                              fontSize: "12px", fontWeight: 500, background: "transparent",
                              border: "none", cursor: "pointer", color: "#38BDF8", whiteSpace: "nowrap",
                            }}
                            onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.textDecoration = "underline")}
                            onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.textDecoration = "none")}
                          >
                            Rollback →
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* ── Baseline comparison ────────────────────────────────────────────── */}
      {bench && (() => {
        const champion = bench.champion;
        const rows = [
          {
            model: "LightGBM (Global)",
            algo: "Gradient boosting, 25 features, Optuna-tuned",
            mape: champion.mape,
            rmse: champion.rmse,
            coverage: champion.interval_coverage,
            live: true,
            color: "#38BDF8",
          },
          ...bench.baselines.map((b) => ({
            model: b.name,
            algo: b.algorithm,
            mape: b.mape,
            rmse: b.rmse,
            coverage: b.interval_coverage,
            live: false,
            color: "#5470A0",
          })),
        ];
        const barData = rows.map((r) => ({ label: r.model, mape: r.mape, live: r.live }));
        return (
          <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
            <div className="px-5 py-4" style={{ borderBottom: "1px solid #101E33" }}>
              <p className="section-label">Baseline Comparison</p>
              <p style={{ color: "#3D5888", fontSize: "11px", marginTop: "2px" }}>
                LightGBM (live champion) vs published M5 competition baselines — lower MAPE is better
              </p>
            </div>
            <div className="p-5" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
              {/* Bar chart */}
              <ResponsiveContainer width="100%" height={160}>
                <BarChart data={barData} margin={{ top: 4, right: 8, left: -12, bottom: 4 }} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" horizontal={false} />
                  <XAxis
                    type="number"
                    tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                    tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
                    axisLine={false} tickLine={false}
                  />
                  <YAxis
                    type="category" dataKey="label" width={110}
                    tick={{ fill: "#7090BC", fontSize: 11, fontFamily: "Outfit" }}
                    axisLine={false} tickLine={false}
                  />
                  <Tooltip content={<BaselineTooltip />} />
                  <Bar dataKey="mape" name="MAPE" radius={[0, 3, 3, 0]}>
                    {barData.map((entry, i) => (
                      <Cell
                        key={i}
                        fill={entry.live ? "rgba(56,189,248,0.7)" : "rgba(84,112,160,0.35)"}
                        style={{ filter: entry.live ? "drop-shadow(0 0 6px rgba(56,189,248,0.5))" : "none" }}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
              {/* Detail table */}
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "12px" }}>
                  <thead>
                    <tr>
                      {["Model", "Algorithm", "MAPE ↓", "Coverage ↑", "Source"].map((h) => (
                        <th key={h} style={{ textAlign: "left", padding: "6px 12px", color: "#3D5888", fontSize: "10px", fontWeight: 600, letterSpacing: "0.08em", textTransform: "uppercase", borderBottom: "1px solid #101E33" }}>
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.model} style={{ borderBottom: "1px solid #0D1828" }}>
                        <td style={{ padding: "10px 12px", color: r.live ? "#67E8F9" : "#7090BC", fontWeight: r.live ? 700 : 400, fontFamily: "Outfit" }}>
                          {r.model}{r.live && <span style={{ marginLeft: "6px", fontSize: "9px", background: "rgba(56,189,248,0.15)", color: "#38BDF8", border: "1px solid rgba(56,189,248,0.3)", borderRadius: "4px", padding: "1px 5px" }}>LIVE</span>}
                        </td>
                        <td style={{ padding: "10px 12px", color: "#5470A0", fontSize: "11px" }}>{r.algo}</td>
                        <td style={{ padding: "10px 12px", fontFamily: "JetBrains Mono", fontWeight: 700, color: r.live ? "#34D399" : "#7090BC" }}>
                          {pct(r.mape)}
                        </td>
                        <td style={{ padding: "10px 12px", fontFamily: "JetBrains Mono", color: r.coverage >= 0.78 ? "#34D399" : "#FBBF24" }}>
                          {pct(r.coverage)}
                        </td>
                        <td style={{ padding: "10px 12px", color: "#3D5888", fontSize: "11px" }}>
                          {r.live ? "model_registry DB (live)" : bench.baselines.find((b) => b.name === r.model)?.source ?? "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        );
      })()}

      {/* ── Walk-forward CV results ────────────────────────────────────────── */}
      {bench && (() => {
        const cvData = bench.cv_results.map((f) => ({ name: `Fold ${f.fold}`, mape: f.mape, coverage: f.coverage }));
        const avgMape = bench.cv_results.reduce((s, f) => s + f.mape, 0) / bench.cv_results.length;
        const avgCov  = bench.cv_results.reduce((s, f) => s + f.coverage, 0) / bench.cv_results.length;
        return (
          <div className="rounded-xl" style={{ background: "#0A1221", border: "1px solid #192D4A", overflow: "hidden" }}>
            <div className="px-5 py-4" style={{ borderBottom: "1px solid #101E33", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "8px" }}>
              <div>
                <p className="section-label">Walk-Forward Cross-Validation</p>
                <p style={{ color: "#3D5888", fontSize: "11px", marginTop: "2px" }}>
                  {bench.methodology.cv_strategy} — {bench.methodology.no_leakage}
                </p>
              </div>
              <div className="flex gap-6">
                <div style={{ textAlign: "right" }}>
                  <p style={{ color: "#3D5888", fontSize: "10px", textTransform: "uppercase", letterSpacing: "0.08em" }}>Avg MAPE</p>
                  <p style={{ color: "#67E8F9", fontFamily: "JetBrains Mono", fontWeight: 700, fontSize: "16px" }}>{pct(avgMape)}</p>
                </div>
                <div style={{ textAlign: "right" }}>
                  <p style={{ color: "#3D5888", fontSize: "10px", textTransform: "uppercase", letterSpacing: "0.08em" }}>Avg Coverage</p>
                  <p style={{ color: "#34D399", fontFamily: "JetBrains Mono", fontWeight: 700, fontSize: "16px" }}>{pct(avgCov)}</p>
                </div>
              </div>
            </div>
            <div className="p-5" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "20px" }}>
              {/* MAPE line */}
              <div>
                <p style={{ color: "#5470A0", fontSize: "11px", marginBottom: "10px" }}>MAPE per fold</p>
                <ResponsiveContainer width="100%" height={130}>
                  <LineChart data={cvData} margin={{ top: 4, right: 8, left: -12, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "#5470A0", fontSize: 10 }} axisLine={false} tickLine={false} />
                    <YAxis tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
                    <Tooltip content={<BaselineTooltip />} />
                    <Line type="monotone" dataKey="mape" name="MAPE" stroke="#38BDF8" strokeWidth={2} dot={{ fill: "#38BDF8", r: 4 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              {/* Fold detail */}
              <div>
                <p style={{ color: "#5470A0", fontSize: "11px", marginBottom: "10px" }}>Fold details</p>
                <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                  {bench.cv_results.map((f) => (
                    <div key={f.fold} style={{ display: "flex", alignItems: "center", gap: "10px", padding: "6px 10px", borderRadius: "6px", background: "#0D1828" }}>
                      <span style={{ color: "#3D5888", fontSize: "10px", fontWeight: 600, minWidth: "40px" }}>Fold {f.fold}</span>
                      <span style={{ color: "#5470A0", fontSize: "10px", fontFamily: "JetBrains Mono", flex: 1 }}>{f.test_start} → {f.test_end}</span>
                      <span style={{ color: "#67E8F9", fontFamily: "JetBrains Mono", fontSize: "11px", fontWeight: 700 }}>{pct(f.mape)}</span>
                      <span style={{ color: f.coverage >= 0.78 ? "#34D399" : "#FBBF24", fontFamily: "JetBrains Mono", fontSize: "11px" }}>{pct(f.coverage)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        );
      })()}

      {/* ── Business impact + Features + Tuning ───────────────────────────── */}
      {bench && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "16px" }}>

          {/* Business impact */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A", gridColumn: "1 / 2" }}>
            <p className="section-label mb-3">Business Impact</p>
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              {[
                { label: "MAPE vs ARIMA", value: `−${bench.business_impact.mape_improvement_vs_arima_pct}%`, color: "#34D399" },
                { label: "MAPE vs Prophet", value: `−${bench.business_impact.mape_improvement_vs_prophet_pct}%`, color: "#34D399" },
                { label: "Stockout reduction", value: `~${bench.business_impact.estimated_stockout_reduction_pct}%`, color: "#38BDF8" },
                { label: "Holding cost reduction", value: `~${bench.business_impact.estimated_holding_cost_reduction_pct}%`, color: "#38BDF8" },
              ].map(({ label, value, color }) => (
                <div key={label} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "6px 0", borderBottom: "1px solid #0D1828" }}>
                  <span style={{ color: "#5470A0", fontSize: "12px" }}>{label}</span>
                  <span style={{ color, fontFamily: "JetBrains Mono", fontWeight: 700, fontSize: "13px" }}>{value}</span>
                </div>
              ))}
              <p style={{ color: "#3D5888", fontSize: "10px", marginTop: "4px", lineHeight: 1.5 }}>
                Cost model: {bench.business_impact.cost_model}
              </p>
              <p style={{ color: "#3D5888", fontSize: "10px", lineHeight: 1.5 }}>
                Promotion: ≥{(bench.business_impact.promotion_threshold_mape_improvement * 100).toFixed(0)}% MAPE improvement · {bench.business_impact.shadow_deployment_days}d shadow deployment
              </p>
            </div>
          </div>

          {/* Feature engineering */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
            <p className="section-label mb-3">Feature Engineering ({bench.features.length} features)</p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "5px" }}>
              {bench.features.map((f) => (
                <span
                  key={f}
                  style={{
                    fontSize: "10px", fontFamily: "JetBrains Mono",
                    padding: "2px 7px", borderRadius: "4px",
                    background: f.startsWith("lag_") ? "rgba(56,189,248,0.1)" :
                                f.startsWith("rolling_") ? "rgba(52,211,153,0.1)" :
                                f.startsWith("snap_") ? "rgba(251,191,36,0.1)" :
                                "rgba(84,112,160,0.15)",
                    color: f.startsWith("lag_") ? "#67E8F9" :
                           f.startsWith("rolling_") ? "#34D399" :
                           f.startsWith("snap_") ? "#FBBF24" :
                           "#7090BC",
                    border: "1px solid rgba(255,255,255,0.04)",
                  }}
                >
                  {f}
                </span>
              ))}
            </div>
            <div className="flex gap-3 mt-3" style={{ flexWrap: "wrap" }}>
              {[["Lag", "#67E8F9", "rgba(56,189,248,0.1)"], ["Rolling", "#34D399", "rgba(52,211,153,0.1)"], ["SNAP", "#FBBF24", "rgba(251,191,36,0.1)"], ["Other", "#7090BC", "rgba(84,112,160,0.15)"]].map(([l, c, bg]) => (
                <span key={l} style={{ fontSize: "9px", display: "flex", alignItems: "center", gap: "4px", color: c }}>
                  <span style={{ width: "8px", height: "8px", borderRadius: "2px", background: bg, display: "inline-block" }} />{l}
                </span>
              ))}
            </div>
          </div>

          {/* Optuna tuning */}
          <div className="rounded-xl p-5" style={{ background: "#0A1221", border: "1px solid #192D4A" }}>
            <p className="section-label mb-1">Hyperparameter Tuning</p>
            <p style={{ color: "#3D5888", fontSize: "11px", marginBottom: "12px" }}>
              {bench.tuning.optimizer} · {bench.tuning.sampler} · {bench.tuning.trials} trials
            </p>
            <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
              {Object.entries(bench.tuning.best_params).map(([k, v]) => (
                <div key={k} style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ color: "#5470A0", fontSize: "11px", fontFamily: "JetBrains Mono" }}>{k}</span>
                  <span style={{ color: "#A0B8D8", fontFamily: "JetBrains Mono", fontSize: "11px", fontWeight: 600 }}>{v}</span>
                </div>
              ))}
            </div>
            <p style={{ color: "#3D5888", fontSize: "10px", marginTop: "10px" }}>
              Objective: {bench.tuning.objective}
            </p>
          </div>
        </div>
      )}

      {/* ── Promotion rules ────────────────────────────────────────────────── */}
      {bench && (
        <div className="rounded-xl p-5" style={{ background: "rgba(56,189,248,0.03)", border: "1px solid rgba(56,189,248,0.1)" }}>
          <p className="section-label mb-3">Model Promotion Rules</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "10px" }}>
            {bench.methodology.promotion_rules.map((rule, i) => (
              <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: "8px", minWidth: "220px", flex: 1 }}>
                <span style={{ width: "16px", height: "16px", borderRadius: "50%", background: "rgba(56,189,248,0.15)", color: "#38BDF8", fontSize: "9px", fontWeight: 700, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, marginTop: "1px" }}>
                  {i + 1}
                </span>
                <span style={{ color: "#7090BC", fontSize: "12px", lineHeight: 1.5 }}>{rule}</span>
              </div>
            ))}
          </div>
          <p style={{ color: "#3D5888", fontSize: "11px", marginTop: "12px" }}>
            Dataset: {bench.methodology.dataset}
          </p>
        </div>
      )}

      {rollbackTarget && (
        <RollbackModal target={rollbackTarget} onClose={() => setRollbackTarget(null)} />
      )}
    </div>
  );
}
