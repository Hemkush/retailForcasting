import { Bell, LogOut } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuthStore } from "../../store/authStore";
import { useAlertStore } from "../../store/alertStore";

function LiveClock() {
  const [time, setTime] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <span className="font-mono text-xs tabular-nums" style={{ color: "#3D5888" }}>
      {time.toUTCString().slice(17, 25)} UTC
    </span>
  );
}

export default function Header() {
  const { user, logout } = useAuthStore();
  const alertCount = useAlertStore((s) => s.alertCount);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <header
      className="h-12 flex items-center justify-between px-6 shrink-0"
      style={{
        background: "rgba(10,18,33,0.95)",
        borderBottom: "1px solid #101E33",
        backdropFilter: "blur(12px)",
      }}
    >
      {/* Left: breadcrumb / status */}
      <div className="flex items-center gap-3">
        <LiveClock />
        <span style={{ color: "#192D4A" }}>·</span>
        <span className="flex items-center gap-1.5 text-xs" style={{ color: "#3D5888" }}>
          <span
            className="inline-block w-1.5 h-1.5 rounded-full"
            style={{ background: "#34D399", boxShadow: "0 0 6px rgba(52,211,153,0.8)" }}
          />
          All systems operational
        </span>
      </div>

      {/* Right: alerts + user */}
      <div className="flex items-center gap-4">
        {/* Alert bell */}
        <button
          className="relative flex items-center justify-center w-8 h-8 rounded-lg transition-all duration-150"
          style={{ color: "#5470A0", background: "transparent" }}
          onMouseEnter={(e) => {
            (e.currentTarget as HTMLButtonElement).style.background = "#101E33";
            (e.currentTarget as HTMLButtonElement).style.color = "#38BDF8";
          }}
          onMouseLeave={(e) => {
            (e.currentTarget as HTMLButtonElement).style.background = "transparent";
            (e.currentTarget as HTMLButtonElement).style.color = "#5470A0";
          }}
        >
          <Bell size={15} />
          {alertCount > 0 && (
            <span
              className="absolute -top-1 -right-1 flex items-center justify-center w-4 h-4 rounded-full text-[9px] font-bold"
              style={{
                background: "#EF4444",
                color: "white",
                boxShadow: "0 0 8px rgba(239,68,68,0.6)",
              }}
            >
              {alertCount > 9 ? "9+" : alertCount}
            </span>
          )}
        </button>

        {/* Divider */}
        <div className="w-px h-4" style={{ background: "#192D4A" }} />

        {/* Role chip */}
        <span
          className="text-[10px] font-bold px-2 py-0.5 rounded tracking-widest uppercase"
          style={{
            background: user?.role === "PLANNER" ? "rgba(251,191,36,0.1)" : "rgba(56,189,248,0.1)",
            color:      user?.role === "PLANNER" ? "#FBBF24"              : "#38BDF8",
            border:     `1px solid ${user?.role === "PLANNER" ? "rgba(251,191,36,0.2)" : "rgba(56,189,248,0.2)"}`,
          }}
        >
          {user?.role ?? "—"}
        </span>

        {/* Email */}
        <span className="text-xs hidden sm:block" style={{ color: "#5470A0" }}>
          {user?.email}
        </span>

        {/* Logout */}
        <button
          onClick={handleLogout}
          className="flex items-center gap-1.5 text-xs font-medium transition-colors duration-150"
          style={{ color: "#5470A0" }}
          onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.color = "#F87171")}
          onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.color = "#5470A0")}
        >
          <LogOut size={13} />
          <span className="hidden sm:inline">Logout</span>
        </button>
      </div>
    </header>
  );
}
