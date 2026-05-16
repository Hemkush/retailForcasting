import { useState } from "react";
import { Info } from "lucide-react";

interface KPIInfo {
  what: string;
  formula?: string;
  meaning: string;
}

interface Props {
  title: string;
  value: string | number | null;
  unit?: string;
  description?: string;
  accent?: "sky" | "violet" | "emerald" | "amber";
  info?: KPIInfo;
}

const ACCENT_MAP = {
  sky:     { color: "#67E8F9", glow: "rgba(56,189,248,0.15)",   border: "rgba(56,189,248,0.2)"  },
  violet:  { color: "#A5B4FC", glow: "rgba(129,140,248,0.15)",  border: "rgba(129,140,248,0.2)" },
  emerald: { color: "#6EE7B7", glow: "rgba(52,211,153,0.15)",   border: "rgba(52,211,153,0.2)"  },
  amber:   { color: "#FCD34D", glow: "rgba(251,191,36,0.15)",   border: "rgba(251,191,36,0.2)"  },
};

export default function KPICard({ title, value, unit, description, accent = "sky", info }: Props) {
  const { color, glow, border } = ACCENT_MAP[accent];
  const hasValue = value !== null && value !== undefined;
  const [tooltipVisible, setTooltipVisible] = useState(false);

  return (
    <div
      className="rounded-xl p-5 transition-all duration-200"
      style={{
        background: "#0A1221",
        border: `1px solid #192D4A`,
        boxShadow: "0 1px 3px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.03)",
        position: "relative",
      }}
      onMouseEnter={(e) => {
        (e.currentTarget as HTMLDivElement).style.borderColor = border;
        (e.currentTarget as HTMLDivElement).style.boxShadow = `0 0 0 1px ${border}, 0 4px 20px rgba(0,0,0,0.5), 0 0 24px ${glow}`;
      }}
      onMouseLeave={(e) => {
        (e.currentTarget as HTMLDivElement).style.borderColor = "#192D4A";
        (e.currentTarget as HTMLDivElement).style.boxShadow = "0 1px 3px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.03)";
      }}
    >
      {/* Header row */}
      <div className="flex items-start justify-between mb-3" style={{ gap: "8px" }}>
        <p className="section-label" style={{ margin: 0 }}>{title}</p>

        {info && (
          <div
            style={{ position: "relative", flexShrink: 0 }}
            onMouseEnter={() => setTooltipVisible(true)}
            onMouseLeave={() => setTooltipVisible(false)}
          >
            <Info
              size={13}
              style={{
                color: tooltipVisible ? color : "#3D5888",
                cursor: "default",
                transition: "color 0.15s",
                display: "block",
                marginTop: "1px",
              }}
            />

            {/* Tooltip */}
            {tooltipVisible && (
              <div
                style={{
                  position: "absolute",
                  top: "calc(100% + 8px)",
                  right: 0,
                  width: "220px",
                  background: "#0D1828",
                  border: `1px solid ${border}`,
                  borderRadius: "10px",
                  padding: "12px 14px",
                  zIndex: 50,
                  boxShadow: `0 8px 32px rgba(0,0,0,0.6), 0 0 0 1px rgba(255,255,255,0.03) inset`,
                  pointerEvents: "none",
                }}
              >
                {/* Arrow */}
                <div
                  style={{
                    position: "absolute",
                    top: "-5px",
                    right: "6px",
                    width: "8px",
                    height: "8px",
                    background: "#0D1828",
                    border: `1px solid ${border}`,
                    borderBottom: "none",
                    borderRight: "none",
                    transform: "rotate(45deg)",
                  }}
                />

                <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                  <div>
                    <p style={{ fontSize: "9px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: color, marginBottom: "3px" }}>
                      What it is
                    </p>
                    <p style={{ fontSize: "11px", color: "#A0B8D8", lineHeight: 1.5 }}>{info.what}</p>
                  </div>

                  {info.formula && (
                    <div>
                      <p style={{ fontSize: "9px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#5470A0", marginBottom: "3px" }}>
                        Formula
                      </p>
                      <p style={{ fontSize: "11px", color: "#7090BC", fontFamily: "JetBrains Mono, monospace", lineHeight: 1.5 }}>
                        {info.formula}
                      </p>
                    </div>
                  )}

                  <div>
                    <p style={{ fontSize: "9px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#5470A0", marginBottom: "3px" }}>
                      What it means
                    </p>
                    <p style={{ fontSize: "11px", color: "#A0B8D8", lineHeight: 1.5 }}>{info.meaning}</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      <p style={{
        fontFamily: "JetBrains Mono, monospace",
        fontWeight: 600,
        fontSize: "28px",
        letterSpacing: "-0.03em",
        color: hasValue ? color : "#213557",
        lineHeight: 1,
        marginBottom: "8px",
      }}>
        {hasValue ? (
          <>
            {value}
            {unit && (
              <span style={{ fontSize: "14px", fontWeight: 400, color: "#5470A0", marginLeft: "4px" }}>
                {unit}
              </span>
            )}
          </>
        ) : (
          "—"
        )}
      </p>

      {description && (
        <p className="text-xs" style={{ color: "#3D5888" }}>{description}</p>
      )}
    </div>
  );
}
