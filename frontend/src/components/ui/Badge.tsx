interface Props {
  severity: "LOW" | "MEDIUM" | "HIGH" | string;
  label?: string;
}

const STYLE_MAP: Record<string, { color: string; bg: string; border: string; dot?: string }> = {
  LOW:      { color: "#6EE7B7", bg: "rgba(52,211,153,0.08)",  border: "rgba(52,211,153,0.2)",  dot: "#34D399" },
  MEDIUM:   { color: "#FCD34D", bg: "rgba(251,191,36,0.08)",  border: "rgba(251,191,36,0.2)",  dot: "#FBBF24" },
  HIGH:     { color: "#FCA5A5", bg: "rgba(239,68,68,0.08)",   border: "rgba(239,68,68,0.2)",   dot: "#EF4444" },
  INFO:     { color: "#67E8F9", bg: "rgba(56,189,248,0.08)",  border: "rgba(56,189,248,0.2)",  dot: "#38BDF8" },
  WARNING:  { color: "#FCD34D", bg: "rgba(251,191,36,0.08)",  border: "rgba(251,191,36,0.2)",  dot: "#FBBF24" },
  CRITICAL: { color: "#FCA5A5", bg: "rgba(239,68,68,0.08)",   border: "rgba(239,68,68,0.2)",   dot: "#EF4444" },
};

const DEFAULT_STYLE = { color: "#A0B8D8", bg: "rgba(160,184,216,0.08)", border: "rgba(160,184,216,0.2)" };

export default function Badge({ severity, label }: Props) {
  const s = STYLE_MAP[severity] ?? DEFAULT_STYLE;
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-semibold"
      style={{ color: s.color, background: s.bg, border: `1px solid ${s.border}` }}
    >
      {s.dot && (
        <span
          className="inline-block w-1.5 h-1.5 rounded-full shrink-0"
          style={{ background: s.dot, boxShadow: `0 0 4px ${s.dot}` }}
        />
      )}
      {label ?? severity}
    </span>
  );
}
