import { NavLink } from "react-router-dom";
import { BarChart2, Bell, Brain, GitMerge, Home, ListChecks, Scale } from "lucide-react";
import { useAuthStore } from "../../store/authStore";

const NAV_ITEMS = [
  { to: "/dashboard",   label: "Dashboard",    icon: Home      },
  { to: "/forecasts",   label: "Forecasts",    icon: BarChart2 },
  { to: "/drift",       label: "Drift",        icon: Bell      },
  { to: "/agents",      label: "Agents",       icon: Brain     },
  { to: "/models",      label: "Models",       icon: GitMerge  },
  { to: "/fairness",    label: "Fairness",     icon: Scale     },
];

const PLANNER_ITEMS = [
  { to: "/review-queue", label: "Review Queue", icon: ListChecks },
];

export default function Sidebar() {
  const { user } = useAuthStore();
  const role = user?.role;

  return (
    <aside
      className="w-60 flex flex-col h-full shrink-0"
      style={{
        background: "linear-gradient(180deg, #0A1221 0%, #080F1C 100%)",
        borderRight: "1px solid #192D4A",
      }}
    >
      {/* ── Logo ─────────────────────────────────────────────────────────── */}
      <div className="px-5 py-5" style={{ borderBottom: "1px solid #101E33" }}>
        <div className="flex items-center gap-3">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
            style={{
              background: "linear-gradient(135deg, #0284C7 0%, #38BDF8 100%)",
              boxShadow: "0 0 16px rgba(56,189,248,0.4), 0 2px 4px rgba(0,0,0,0.4)",
            }}
          >
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
              <path d="M1 10L4.5 5.5L7.5 8.5L11 3" stroke="white" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="11" cy="3" r="1.4" fill="white" />
            </svg>
          </div>
          <div>
            <p className="text-sm font-700 leading-none" style={{ color: "#EBF4FF", fontWeight: 700, letterSpacing: "-0.01em" }}>
              Demand-IQ
            </p>
            <p className="text-[10px] mt-0.5" style={{ color: "#3D5888" }}>
              AI Platform
            </p>
          </div>
        </div>
      </div>

      {/* ── Navigation ───────────────────────────────────────────────────── */}
      <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
        <p className="section-label px-3 mb-3">Core</p>

        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/dashboard"}
            style={({ isActive }) => ({
              display: "flex",
              alignItems: "center",
              gap: "10px",
              padding: "8px 12px",
              borderRadius: "8px",
              fontSize: "13px",
              fontWeight: 500,
              textDecoration: "none",
              position: "relative",
              transition: "all 0.15s ease",
              color:      isActive ? "#38BDF8" : "#7090BC",
              background: isActive ? "rgba(56,189,248,0.08)" : "transparent",
              border:     isActive ? "1px solid rgba(56,189,248,0.15)" : "1px solid transparent",
            })}
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <span
                    style={{
                      position: "absolute",
                      left: 0,
                      top: "50%",
                      transform: "translateY(-50%)",
                      width: "2px",
                      height: "16px",
                      borderRadius: "2px",
                      background: "#38BDF8",
                      boxShadow: "0 0 8px rgba(56,189,248,0.8)",
                    }}
                  />
                )}
                <Icon
                  size={14}
                  style={{ color: isActive ? "#38BDF8" : "#5470A0", flexShrink: 0 }}
                />
                {label}
              </>
            )}
          </NavLink>
        ))}

        {role === "PLANNER" && (
          <>
            <p className="section-label px-3 mt-5 mb-3">Planner</p>
            {PLANNER_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                style={({ isActive }) => ({
                  display: "flex",
                  alignItems: "center",
                  gap: "10px",
                  padding: "8px 12px",
                  borderRadius: "8px",
                  fontSize: "13px",
                  fontWeight: 500,
                  textDecoration: "none",
                  position: "relative",
                  transition: "all 0.15s ease",
                  color:      isActive ? "#FBBF24" : "#7090BC",
                  background: isActive ? "rgba(251,191,36,0.08)" : "transparent",
                  border:     isActive ? "1px solid rgba(251,191,36,0.15)" : "1px solid transparent",
                })}
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <span
                        style={{
                          position: "absolute",
                          left: 0,
                          top: "50%",
                          transform: "translateY(-50%)",
                          width: "2px",
                          height: "16px",
                          borderRadius: "2px",
                          background: "#FBBF24",
                          boxShadow: "0 0 8px rgba(251,191,36,0.8)",
                        }}
                      />
                    )}
                    <Icon size={14} style={{ color: isActive ? "#FBBF24" : "#5470A0", flexShrink: 0 }} />
                    {label}
                  </>
                )}
              </NavLink>
            ))}
          </>
        )}
      </nav>

      {/* ── User footer ──────────────────────────────────────────────────── */}
      <div className="px-4 py-4" style={{ borderTop: "1px solid #101E33" }}>
        <div className="flex items-center gap-2.5 px-1">
          <div
            className="w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-bold shrink-0"
            style={{
              background: "linear-gradient(135deg, #192D4A, #213557)",
              color: "#38BDF8",
              border: "1px solid #2C4470",
            }}
          >
            {user?.email?.[0]?.toUpperCase() ?? "U"}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium truncate" style={{ color: "#A0B8D8" }}>
              {user?.email ?? "—"}
            </p>
            <p className="text-[10px]" style={{ color: "#3D5888" }}>{role}</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
