import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

interface DataPoint { feature: string; psi: number; }
interface Props { data: DataPoint[]; threshold?: number; }

const PSI_THRESHOLD = 0.2;

function DarkTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: "#0D1828", border: "1px solid #213557", borderRadius: "8px",
      padding: "10px 12px", fontFamily: "JetBrains Mono, monospace", fontSize: "11px",
    }}>
      <p style={{ color: "#A0B8D8", marginBottom: "4px", fontFamily: "Outfit", fontSize: "12px" }}>{label}</p>
      <p style={{ color: "#67E8F9" }}>PSI: <span style={{ fontWeight: 600 }}>{payload[0].value.toFixed(4)}</span></p>
    </div>
  );
}

export default function DriftChart({ data, threshold = PSI_THRESHOLD }: Props) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 30 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
        <XAxis
          dataKey="feature"
          tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
          angle={-30}
          textAnchor="end"
          axisLine={{ stroke: "#192D4A" }}
          tickLine={false}
        />
        <YAxis
          tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip content={<DarkTooltip />} />
        <ReferenceLine
          y={threshold}
          stroke="rgba(239,68,68,0.6)"
          strokeDasharray="4 4"
          label={{ value: "Threshold", fill: "#F87171", fontSize: 10, fontFamily: "Outfit" }}
        />
        <Bar dataKey="psi" name="PSI Score" radius={[3, 3, 0, 0]}>
          {data.map((entry, i) => (
            <Cell
              key={i}
              fill={entry.psi >= threshold ? "rgba(239,68,68,0.7)" : "rgba(56,189,248,0.6)"}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
