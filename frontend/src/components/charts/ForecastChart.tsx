import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ForecastOverride, ForecastPoint } from "../../types/api";

interface ChartRow {
  date: string;
  forecast: number;
  lower_80: number;
  band: number;
  is_override: boolean;
}

interface Props {
  data: ForecastPoint[];
  overrides?: ForecastOverride[];
  onPointClick?: (point: ForecastPoint) => void;
}

const REASON_LABELS: Record<string, string> = {
  PROMO_NOT_IN_DATA: "Promo not in data",
  LOCAL_KNOWLEDGE:   "Local knowledge",
  SUPPLY_CONSTRAINT: "Supply constraint",
  OTHER:             "Other",
};

function formatDate(d: string) {
  return new Date(d).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

interface TooltipPayloadEntry { dataKey: string; value: number; name: string; }
interface CustomTooltipProps {
  active?: boolean;
  payload?: TooltipPayloadEntry[];
  label?: string;
  overrideMap: Map<string, string>;
  clickable: boolean;
}

function ChartTooltip({ active, payload, label, overrideMap, clickable }: CustomTooltipProps) {
  if (!active || !label) return null;
  const isOverride = overrideMap.has(label);
  const reason     = overrideMap.get(label);
  const forecast   = payload?.find((p) => p.dataKey === "forecast")?.value;
  const lower      = payload?.find((p) => p.dataKey === "lower_80")?.value;
  const band       = payload?.find((p) => p.dataKey === "band")?.value;

  return (
    <div
      style={{
        background: "#0D1828",
        border: "1px solid #213557",
        borderRadius: "10px",
        boxShadow: "0 8px 24px rgba(0,0,0,0.6)",
        padding: "12px",
        minWidth: "180px",
        fontFamily: "JetBrains Mono, monospace",
        fontSize: "11px",
      }}
    >
      <p style={{ color: "#A0B8D8", fontFamily: "Outfit, sans-serif", fontSize: "12px", fontWeight: 600, marginBottom: "8px" }}>
        {formatDate(label)}
      </p>
      {isOverride && (
        <p style={{ color: "#FBBF24", fontWeight: 600, marginBottom: "6px" }}>
          ✦ Override: {REASON_LABELS[reason ?? ""] ?? reason}
        </p>
      )}
      {forecast != null && (
        <p style={{ color: "#67E8F9" }}>
          Forecast: <span style={{ fontWeight: 600 }}>{forecast.toFixed(1)}</span>
        </p>
      )}
      {lower != null && band != null && (
        <p style={{ color: "#5470A0", marginTop: "4px" }}>
          80% PI: [{lower.toFixed(1)}, {(lower + band).toFixed(1)}]
        </p>
      )}
      {clickable && !isOverride && (
        <p style={{ color: "#38BDF8", marginTop: "8px", paddingTop: "6px", borderTop: "1px solid #192D4A", fontSize: "10px" }}>
          Click to add override →
        </p>
      )}
    </div>
  );
}

export default function ForecastChart({ data, overrides, onPointClick }: Props) {
  const overrideMap = new Map<string, string>(
    (overrides ?? []).map((o) => [o.override_date, o.reason])
  );

  const chartData: ChartRow[] = data.map((p) => ({
    date:        p.date,
    forecast:    p.forecast,
    lower_80:    p.lower_80,
    band:        p.upper_80 - p.lower_80,
    is_override: p.is_override,
  }));

  const overrideDots = data.filter((p) => p.is_override);

  const handleClick = (chartState: { activeLabel?: string }) => {
    if (!onPointClick || !chartState.activeLabel) return;
    const point = data.find((p) => p.date === chartState.activeLabel);
    if (point) onPointClick(point);
  };

  return (
    <ResponsiveContainer width="100%" height={320}>
      <ComposedChart
        data={chartData}
        margin={{ top: 8, right: 20, left: 0, bottom: 4 }}
        onClick={onPointClick ? handleClick : undefined}
        style={onPointClick ? { cursor: "pointer" } : undefined}
      >
        <CartesianGrid strokeDasharray="3 3" stroke="#192D4A" vertical={false} />
        <XAxis
          dataKey="date"
          tickFormatter={formatDate}
          tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
          axisLine={{ stroke: "#192D4A" }}
          tickLine={false}
          minTickGap={30}
        />
        <YAxis
          tick={{ fill: "#5470A0", fontSize: 10, fontFamily: "JetBrains Mono" }}
          axisLine={false}
          tickLine={false}
          width={44}
        />
        <Tooltip
          content={(props) => (
            <ChartTooltip
              active={props.active}
              payload={props.payload as TooltipPayloadEntry[] | undefined}
              label={props.label as string | undefined}
              overrideMap={overrideMap}
              clickable={Boolean(onPointClick)}
            />
          )}
        />
        <Legend
          verticalAlign="top"
          height={36}
          formatter={(value) => (
            <span style={{ color: "#7090BC", fontSize: "11px", fontFamily: "Outfit" }}>{value}</span>
          )}
        />

        <Area
          type="monotone"
          dataKey="lower_80"
          stackId="pi"
          stroke="none"
          fill="transparent"
          fillOpacity={0}
          legendType="none"
          activeDot={false}
          name="lower_80"
        />
        <Area
          type="monotone"
          dataKey="band"
          stackId="pi"
          stroke="none"
          fill="rgba(56,189,248,0.08)"
          fillOpacity={1}
          name="80% Interval"
          activeDot={false}
        />
        <Line
          type="monotone"
          dataKey="forecast"
          stroke="#38BDF8"
          strokeWidth={2}
          dot={false}
          activeDot={{ r: 5, fill: "#38BDF8", stroke: "#060B17", strokeWidth: 2 }}
          name="Forecast"
        />
        {overrideDots.map((p) => (
          <ReferenceDot
            key={p.date}
            x={p.date}
            y={p.forecast}
            r={5}
            fill="#FBBF24"
            stroke="#060B17"
            strokeWidth={2}
          />
        ))}
      </ComposedChart>
    </ResponsiveContainer>
  );
}
