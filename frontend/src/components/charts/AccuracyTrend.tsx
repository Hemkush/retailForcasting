import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

interface DataPoint { date: string; mape: number; }
interface Props { data: DataPoint[]; }

function DarkTooltip({ active, payload, label }: { active?: boolean; payload?: { value: number }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: "#0D1828", border: "1px solid #213557", borderRadius: "8px",
      padding: "10px 12px", fontFamily: "JetBrains Mono, monospace", fontSize: "11px",
    }}>
      <p style={{ color: "#A0B8D8", marginBottom: "4px", fontFamily: "Outfit", fontSize: "12px" }}>{label}</p>
      <p style={{ color: "#67E8F9" }}>MAPE: <span style={{ fontWeight: 600 }}>{(payload[0].value * 100).toFixed(2)}%</span></p>
    </div>
  );
}

export default function AccuracyTrend({ data }: Props) {
  return (
    <ResponsiveContainer width="100%" height={200}>
      <AreaChart data={data} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
        <defs>
          <linearGradient id="mapeGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%"  stopColor="#38BDF8" stopOpacity={0.3} />
            <stop offset="95%" stopColor="#38BDF8" stopOpacity={0}   />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
        <XAxis
          dataKey="date"
          tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
          axisLine={{ stroke: "#192D4A" }}
          tickLine={false}
        />
        <YAxis
          tickFormatter={(v) => `${(v * 100).toFixed(1)}%`}
          tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip content={<DarkTooltip />} />
        <Area
          type="monotone"
          dataKey="mape"
          stroke="#38BDF8"
          strokeWidth={2}
          fill="url(#mapeGrad)"
          name="MAPE"
          dot={false}
          activeDot={{ r: 4, fill: "#38BDF8", stroke: "#060B17", strokeWidth: 2 }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
