import { useNavigate } from "react-router-dom";
import { useAuthStore } from "../store/authStore";

const FEATURES = [
  {
    icon: (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
        <path d="M2 15L6 9L10 12L15 5L18 8" stroke="#38BDF8" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="18" cy="8" r="1.8" fill="#38BDF8" />
      </svg>
    ),
    color: "#38BDF8",
    bg: "rgba(56,189,248,0.06)",
    border: "rgba(56,189,248,0.15)",
    title: "Real-Time Demand Forecasting",
    outcome: "Cut stockouts by up to 50%",
    desc: "AI-powered forecasts across every store and SKU, refreshed automatically as sales patterns change — no spreadsheets, no manual updates.",
  },
  {
    icon: (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
        <circle cx="10" cy="10" r="3" stroke="#A5B4FC" strokeWidth="1.8" />
        <path d="M10 2v2M10 16v2M2 10h2M16 10h2M4.22 4.22l1.42 1.42M14.36 14.36l1.42 1.42M4.22 15.78l1.42-1.42M14.36 5.64l1.42-1.42" stroke="#A5B4FC" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
    color: "#A5B4FC",
    bg: "rgba(129,140,248,0.06)",
    border: "rgba(129,140,248,0.15)",
    title: "Self-Healing Model Pipeline",
    outcome: "Zero manual retraining effort",
    desc: "The system detects when its own forecasts degrade, diagnoses why, and retrains automatically — keeping accuracy sharp without any data science team.",
  },
  {
    icon: (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
        <path d="M10 2L12.5 7H18L13.5 10.5L15.5 16L10 12.5L4.5 16L6.5 10.5L2 7H7.5L10 2Z" stroke="#FCD34D" strokeWidth="1.8" strokeLinejoin="round" />
      </svg>
    ),
    color: "#FCD34D",
    bg: "rgba(251,191,36,0.06)",
    border: "rgba(251,191,36,0.15)",
    title: "AI Root Cause Diagnosis",
    outcome: "Know why forecasts drift, instantly",
    desc: "When demand unexpectedly shifts, the AI classifies the cause — seasonal change, promotion effect, or external shock — and takes the right corrective action.",
  },
  {
    icon: (
      <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
        <rect x="3" y="3" width="6" height="6" rx="1.5" stroke="#6EE7B7" strokeWidth="1.8" />
        <rect x="11" y="3" width="6" height="6" rx="1.5" stroke="#6EE7B7" strokeWidth="1.8" />
        <rect x="3" y="11" width="6" height="6" rx="1.5" stroke="#6EE7B7" strokeWidth="1.8" />
        <rect x="11" y="11" width="6" height="6" rx="1.5" stroke="#6EE7B7" strokeWidth="1.8" />
      </svg>
    ),
    color: "#6EE7B7",
    bg: "rgba(52,211,153,0.06)",
    border: "rgba(52,211,153,0.15)",
    title: "Planner Control & Overrides",
    outcome: "AI speed with human judgement",
    desc: "Your team stays in control. Override any forecast for promotions or local knowledge. High-risk decisions always route to human review before taking effect.",
  },
];

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Connect your sales data",
    desc: "Point Demand-IQ at your sales history. It ingests, cleans, and builds 25 predictive features automatically — no data preparation by your team.",
    color: "#38BDF8",
  },
  {
    step: "02",
    title: "AI forecasts and monitors continuously",
    desc: "The system forecasts demand across every store and SKU, then watches its own accuracy in real time. When performance slips, it retrains itself.",
    color: "#A5B4FC",
  },
  {
    step: "03",
    title: "Planners review, override, and act",
    desc: "Your team sees clear recommendations with full AI reasoning. Approve, reject, or override any decision. Every action is logged for audit and compliance.",
    color: "#6EE7B7",
  },
];

const STATS = [
  { value: "< 10%", label: "Target MAPE", sub: "vs 18–22% industry baseline", accent: "#38BDF8" },
  { value: "~50%", label: "MAPE Reduction", sub: "vs ARIMA / Prophet baselines", accent: "#A5B4FC" },
  { value: "60 min", label: "Retraining Cycle", sub: "Fastest autonomous loop in class", accent: "#6EE7B7" },
  { value: "5 nodes", label: "Agent Pipeline", sub: "MonitoringNode → EvaluationNode", accent: "#FCD34D" },
];

export default function Landing() {
  const navigate = useNavigate();
  const token = useAuthStore((s) => s.token);

  const handleCTA = () => {
    if (token) navigate("/dashboard");
    else navigate("/login");
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#060B17",
        fontFamily: "Outfit, sans-serif",
        color: "#EBF4FF",
        overflowX: "hidden",
      }}
    >
      {/* ── Grid background ─────────────────────────────────────────────────── */}
      <div
        style={{
          position: "fixed",
          inset: 0,
          backgroundImage:
            "linear-gradient(rgba(56,189,248,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(56,189,248,0.03) 1px, transparent 1px)",
          backgroundSize: "48px 48px",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      {/* ── Glow orbs ──────────────────────────────────────────────────────── */}
      <div
        style={{
          position: "fixed",
          top: "-200px",
          left: "50%",
          transform: "translateX(-50%)",
          width: "900px",
          height: "600px",
          background: "radial-gradient(ellipse, rgba(56,189,248,0.07) 0%, transparent 65%)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />
      <div
        style={{
          position: "fixed",
          bottom: "-300px",
          right: "-200px",
          width: "700px",
          height: "700px",
          background: "radial-gradient(ellipse, rgba(129,140,248,0.05) 0%, transparent 65%)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      <div style={{ position: "relative", zIndex: 1 }}>

        {/* ── Nav ─────────────────────────────────────────────────────────────── */}
        <nav
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "20px 24px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          {/* Logo */}
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <div
              style={{
                width: "36px",
                height: "36px",
                borderRadius: "9px",
                background: "linear-gradient(135deg, #0284C7, #38BDF8)",
                boxShadow: "0 0 18px rgba(56,189,248,0.45)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
              }}
            >
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <path d="M1.5 12L5 7L8.5 10L13 4" stroke="white" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                <circle cx="13" cy="4" r="1.6" fill="white" />
              </svg>
            </div>
            <div>
              <p style={{ fontSize: "15px", fontWeight: 700, letterSpacing: "-0.01em", color: "#EBF4FF", lineHeight: 1 }}>
                Demand-IQ
              </p>
              <p style={{ fontSize: "10px", color: "#3D5888", marginTop: "2px" }}>
                Autonomous Intelligence Platform
              </p>
            </div>
          </div>

          {/* Nav actions */}
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <a
              href="#how-it-works"
              style={{ fontSize: "13px", color: "#5470A0", textDecoration: "none", transition: "color 0.15s" }}
              onMouseEnter={(e) => ((e.target as HTMLElement).style.color = "#A0B8D8")}
              onMouseLeave={(e) => ((e.target as HTMLElement).style.color = "#5470A0")}
            >
              How it works
            </a>
            <a
              href="#results"
              style={{ fontSize: "13px", color: "#5470A0", textDecoration: "none", transition: "color 0.15s" }}
              onMouseEnter={(e) => ((e.target as HTMLElement).style.color = "#A0B8D8")}
              onMouseLeave={(e) => ((e.target as HTMLElement).style.color = "#5470A0")}
            >
              Results
            </a>
            <button
              onClick={handleCTA}
              style={{
                padding: "7px 18px",
                borderRadius: "8px",
                border: "1px solid rgba(56,189,248,0.3)",
                background: "rgba(56,189,248,0.06)",
                color: "#38BDF8",
                fontSize: "13px",
                fontWeight: 600,
                cursor: "pointer",
                transition: "all 0.15s",
                fontFamily: "Outfit, sans-serif",
              }}
              onMouseEnter={(e) => {
                (e.currentTarget as HTMLButtonElement).style.background = "rgba(56,189,248,0.12)";
                (e.currentTarget as HTMLButtonElement).style.borderColor = "rgba(56,189,248,0.5)";
              }}
              onMouseLeave={(e) => {
                (e.currentTarget as HTMLButtonElement).style.background = "rgba(56,189,248,0.06)";
                (e.currentTarget as HTMLButtonElement).style.borderColor = "rgba(56,189,248,0.3)";
              }}
            >
              {token ? "Go to Dashboard →" : "Sign In →"}
            </button>
          </div>
        </nav>

        {/* ── Hero ─────────────────────────────────────────────────────────────── */}
        <section
          style={{
            maxWidth: "860px",
            margin: "0 auto",
            padding: "80px 24px 60px",
            textAlign: "center",
          }}
        >
          {/* Badge */}
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "8px",
              padding: "5px 14px",
              borderRadius: "20px",
              background: "rgba(56,189,248,0.06)",
              border: "1px solid rgba(56,189,248,0.2)",
              marginBottom: "28px",
            }}
          >
            <span
              style={{
                width: "6px",
                height: "6px",
                borderRadius: "50%",
                background: "#34D399",
                boxShadow: "0 0 8px rgba(52,211,153,0.8)",
                display: "inline-block",
                animation: "pulse 2s infinite",
              }}
            />
            <span style={{ fontSize: "12px", fontWeight: 600, color: "#67E8F9", letterSpacing: "0.02em" }}>
              Live AI pipeline · Retrains every 60 minutes
            </span>
          </div>

          {/* Headline */}
          <h1
            style={{
              fontSize: "clamp(32px, 5vw, 58px)",
              fontWeight: 800,
              letterSpacing: "-0.03em",
              lineHeight: 1.08,
              margin: "0 0 20px",
              background: "linear-gradient(135deg, #EBF4FF 30%, #67E8F9 100%)",
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
            }}
          >
            Retail demand forecasting<br />that fixes itself.
          </h1>

          {/* Subheadline */}
          <p
            style={{
              fontSize: "18px",
              color: "#7090BC",
              lineHeight: 1.65,
              maxWidth: "620px",
              margin: "0 auto 36px",
            }}
          >
            Demand-IQ forecasts demand across every store and SKU, detects when accuracy degrades,
            diagnoses the root cause using GPT-4o-mini, and retrains automatically —
            all while keeping your planners in control of every high-risk decision.
          </p>

          {/* CTAs */}
          <div style={{ display: "flex", gap: "12px", justifyContent: "center", flexWrap: "wrap" }}>
            <button
              onClick={handleCTA}
              style={{
                padding: "12px 28px",
                borderRadius: "10px",
                border: "none",
                background: "linear-gradient(135deg, #0284C7, #38BDF8)",
                color: "white",
                fontSize: "15px",
                fontWeight: 700,
                cursor: "pointer",
                boxShadow: "0 0 28px rgba(56,189,248,0.35)",
                fontFamily: "Outfit, sans-serif",
                transition: "box-shadow 0.2s",
              }}
              onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.boxShadow = "0 0 40px rgba(56,189,248,0.55)")}
              onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.boxShadow = "0 0 28px rgba(56,189,248,0.35)")}
            >
              {token ? "Open Dashboard →" : "Try the Live Demo →"}
            </button>
            <a
              href="#how-it-works"
              style={{
                display: "inline-flex",
                alignItems: "center",
                padding: "12px 24px",
                borderRadius: "10px",
                border: "1px solid #192D4A",
                background: "rgba(255,255,255,0.02)",
                color: "#A0B8D8",
                fontSize: "15px",
                fontWeight: 500,
                cursor: "pointer",
                textDecoration: "none",
                transition: "border-color 0.15s",
              }}
              onMouseEnter={(e) => ((e.currentTarget as HTMLAnchorElement).style.borderColor = "#2A4A6E")}
              onMouseLeave={(e) => ((e.currentTarget as HTMLAnchorElement).style.borderColor = "#192D4A")}
            >
              See how it works
            </a>
          </div>

          {/* Floating metric chips */}
          <div
            style={{
              display: "flex",
              gap: "12px",
              justifyContent: "center",
              flexWrap: "wrap",
              marginTop: "52px",
            }}
          >
            {[
              { label: "MAPE", value: "< 10%", color: "#38BDF8" },
              { label: "vs ARIMA", value: "−50% error", color: "#6EE7B7" },
              { label: "Retraining", value: "60 min cycle", color: "#A5B4FC" },
              { label: "Stockouts", value: "$1.7T problem", color: "#FCD34D" },
            ].map(({ label, value, color }) => (
              <div
                key={label}
                style={{
                  padding: "8px 16px",
                  borderRadius: "10px",
                  background: "#0A1221",
                  border: "1px solid #192D4A",
                  textAlign: "left",
                }}
              >
                <p style={{ fontSize: "10px", color: "#5470A0", letterSpacing: "0.06em", textTransform: "uppercase", marginBottom: "3px" }}>
                  {label}
                </p>
                <p style={{ fontSize: "15px", fontWeight: 700, color, fontFamily: "JetBrains Mono, monospace", letterSpacing: "-0.02em" }}>
                  {value}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* ── Problem section ──────────────────────────────────────────────────── */}
        <section
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "60px 24px",
            borderTop: "1px solid #101E33",
          }}
        >
          <div style={{ maxWidth: "620px", margin: "0 auto 48px", textAlign: "center" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#F87171", marginBottom: "12px" }}>
              The Problem
            </p>
            <h2 style={{ fontSize: "32px", fontWeight: 800, letterSpacing: "-0.025em", lineHeight: 1.15, margin: "0 0 16px", color: "#EBF4FF" }}>
              Retail stockouts cost the world $1.7 trillion every year.
            </h2>
            <p style={{ fontSize: "16px", color: "#7090BC", lineHeight: 1.65 }}>
              Manual planning in spreadsheets, siloed ERP systems, and static ARIMA models
              can't adapt fast enough. When demand shifts overnight, inventory decisions made
              last week become expensive mistakes.
            </p>
          </div>

          {/* Pain points */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
              gap: "16px",
            }}
          >
            {[
              {
                icon: "📊",
                title: "Excel-based demand planning",
                pain: "Breaks down beyond a few hundred SKUs. No real-time adaptation. Planners spend 60% of their time building models instead of making decisions.",
              },
              {
                icon: "⏱️",
                title: "Weekly batch retraining",
                pain: "By the time a model is retrained, the demand shift it missed has already cost you. Seven-day-old models don't reflect today's reality.",
              },
              {
                icon: "🔍",
                title: "No root cause visibility",
                pain: "When accuracy drops, nobody knows if it's a promotion, seasonality, or bad data. Teams debug blindly, wasting analyst time on guesswork.",
              },
              {
                icon: "🚫",
                title: "No audit trail",
                pain: "If a model makes a bad recommendation, there's no record of why. Compliance, governance, and post-mortems are impossible without decision logs.",
              },
            ].map(({ icon, title, pain }) => (
              <div
                key={title}
                style={{
                  padding: "20px",
                  borderRadius: "12px",
                  background: "#0A1221",
                  border: "1px solid #192D4A",
                }}
              >
                <p style={{ fontSize: "22px", marginBottom: "10px" }}>{icon}</p>
                <p style={{ fontSize: "13px", fontWeight: 700, color: "#CDE0F2", marginBottom: "8px" }}>{title}</p>
                <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.6 }}>{pain}</p>
              </div>
            ))}
          </div>
        </section>

        {/* ── How it works ─────────────────────────────────────────────────────── */}
        <section
          id="how-it-works"
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "60px 24px",
            borderTop: "1px solid #101E33",
          }}
        >
          <div style={{ maxWidth: "520px", margin: "0 auto 52px", textAlign: "center" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#38BDF8", marginBottom: "12px" }}>
              How It Works
            </p>
            <h2 style={{ fontSize: "30px", fontWeight: 800, letterSpacing: "-0.025em", lineHeight: 1.2, margin: "0 0 14px", color: "#EBF4FF" }}>
              Three steps. Zero manual model maintenance.
            </h2>
            <p style={{ fontSize: "15px", color: "#7090BC", lineHeight: 1.6 }}>
              Demand-IQ replaces a full data science workflow with an autonomous pipeline
              your planners can trust.
            </p>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "16px", maxWidth: "800px", margin: "0 auto" }}>
            {HOW_IT_WORKS.map(({ step, title, desc, color }, i) => (
              <div
                key={step}
                style={{
                  display: "flex",
                  gap: "24px",
                  alignItems: "flex-start",
                  padding: "24px",
                  borderRadius: "14px",
                  background: "#0A1221",
                  border: "1px solid #192D4A",
                  position: "relative",
                }}
              >
                {/* Step connector line */}
                {i < HOW_IT_WORKS.length - 1 && (
                  <div
                    style={{
                      position: "absolute",
                      left: "44px",
                      bottom: "-17px",
                      width: "1px",
                      height: "17px",
                      background: "linear-gradient(#192D4A, transparent)",
                    }}
                  />
                )}
                {/* Step number */}
                <div
                  style={{
                    width: "44px",
                    height: "44px",
                    borderRadius: "12px",
                    background: `${color}10`,
                    border: `1px solid ${color}25`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    flexShrink: 0,
                    fontFamily: "JetBrains Mono, monospace",
                    fontSize: "13px",
                    fontWeight: 700,
                    color,
                  }}
                >
                  {step}
                </div>
                <div>
                  <p style={{ fontSize: "16px", fontWeight: 700, color: "#EBF4FF", marginBottom: "6px" }}>{title}</p>
                  <p style={{ fontSize: "13px", color: "#7090BC", lineHeight: 1.65 }}>{desc}</p>
                </div>
              </div>
            ))}
          </div>

          {/* AI pipeline diagram */}
          <div
            style={{
              maxWidth: "800px",
              margin: "32px auto 0",
              padding: "20px 24px",
              borderRadius: "14px",
              background: "#080F1B",
              border: "1px solid #192D4A",
            }}
          >
            <p style={{ fontSize: "10px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#3D5888", marginBottom: "14px" }}>
              Under the hood — 5-node LangGraph agent pipeline
            </p>
            <div style={{ display: "flex", alignItems: "center", gap: "0", overflowX: "auto", flexWrap: "nowrap" }}>
              {[
                { name: "Monitoring", color: "#38BDF8", ai: false },
                { name: "Diagnosis", color: "#A5B4FC", ai: true },
                { name: "Decision", color: "#FCD34D", ai: true },
                { name: "Training", color: "#6EE7B7", ai: false },
                { name: "Evaluation", color: "#67E8F9", ai: false },
              ].map(({ name, color, ai }, i) => (
                <div key={name} style={{ display: "flex", alignItems: "center", flexShrink: 0 }}>
                  {i > 0 && (
                    <svg width="20" height="10" viewBox="0 0 20 10" fill="none" style={{ flexShrink: 0 }}>
                      <path d="M0 5H14M11 2L17 5L11 8" stroke="#2A4A6E" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  )}
                  <div
                    style={{
                      padding: "6px 12px",
                      borderRadius: "8px",
                      background: `${color}0D`,
                      border: `1px solid ${color}25`,
                      display: "flex",
                      alignItems: "center",
                      gap: "6px",
                    }}
                  >
                    <span style={{ fontSize: "12px", fontWeight: 600, color, whiteSpace: "nowrap" }}>{name}</span>
                    {ai && (
                      <span
                        style={{
                          fontSize: "8px",
                          fontWeight: 700,
                          padding: "1px 4px",
                          borderRadius: "3px",
                          background: "rgba(129,140,248,0.15)",
                          border: "1px solid rgba(129,140,248,0.3)",
                          color: "#A5B4FC",
                        }}
                      >
                        AI
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
            <p style={{ fontSize: "11px", color: "#3D5888", marginTop: "12px" }}>
              Diagnosis and Decision nodes call OpenAI gpt-4o-mini for root cause classification and action rationale.
              All decisions are logged to an immutable audit trail.
            </p>
          </div>
        </section>

        {/* ── Features ─────────────────────────────────────────────────────────── */}
        <section
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "60px 24px",
            borderTop: "1px solid #101E33",
          }}
        >
          <div style={{ maxWidth: "520px", margin: "0 auto 48px", textAlign: "center" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#A5B4FC", marginBottom: "12px" }}>
              Features
            </p>
            <h2 style={{ fontSize: "30px", fontWeight: 800, letterSpacing: "-0.025em", lineHeight: 1.2, margin: 0, color: "#EBF4FF" }}>
              Built for demand planners, not data scientists.
            </h2>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "16px" }}>
            {FEATURES.map(({ icon, color, bg, border, title, outcome, desc }) => (
              <div
                key={title}
                style={{
                  padding: "24px",
                  borderRadius: "14px",
                  background: "#0A1221",
                  border: "1px solid #192D4A",
                  transition: "border-color 0.2s, box-shadow 0.2s",
                  cursor: "default",
                }}
                onMouseEnter={(e) => {
                  (e.currentTarget as HTMLDivElement).style.borderColor = border;
                  (e.currentTarget as HTMLDivElement).style.boxShadow = `0 0 24px ${bg}`;
                }}
                onMouseLeave={(e) => {
                  (e.currentTarget as HTMLDivElement).style.borderColor = "#192D4A";
                  (e.currentTarget as HTMLDivElement).style.boxShadow = "none";
                }}
              >
                <div
                  style={{
                    width: "40px",
                    height: "40px",
                    borderRadius: "10px",
                    background: bg,
                    border: `1px solid ${border}`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    marginBottom: "16px",
                  }}
                >
                  {icon}
                </div>
                <p style={{ fontSize: "15px", fontWeight: 700, color: "#EBF4FF", marginBottom: "6px" }}>{title}</p>
                <p
                  style={{
                    display: "inline-block",
                    fontSize: "11px",
                    fontWeight: 700,
                    color,
                    background: bg,
                    border: `1px solid ${border}`,
                    borderRadius: "6px",
                    padding: "2px 8px",
                    marginBottom: "10px",
                  }}
                >
                  {outcome}
                </p>
                <p style={{ fontSize: "13px", color: "#5470A0", lineHeight: 1.65 }}>{desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* ── Results / Metrics ────────────────────────────────────────────────── */}
        <section
          id="results"
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "60px 24px",
            borderTop: "1px solid #101E33",
          }}
        >
          <div style={{ maxWidth: "520px", margin: "0 auto 48px", textAlign: "center" }}>
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#6EE7B7", marginBottom: "12px" }}>
              Results
            </p>
            <h2 style={{ fontSize: "30px", fontWeight: 800, letterSpacing: "-0.025em", lineHeight: 1.2, margin: "0 0 14px", color: "#EBF4FF" }}>
              Model performance tied to real business outcomes.
            </h2>
            <p style={{ fontSize: "15px", color: "#7090BC", lineHeight: 1.6 }}>
              Trained and evaluated on the M5 Forecasting Dataset — 30,490 real Walmart
              sales series across 10 stores and 3 states.
            </p>
          </div>

          {/* Big stats */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "16px", marginBottom: "32px" }}>
            {STATS.map(({ value, label, sub, accent }) => (
              <div
                key={label}
                style={{
                  padding: "24px",
                  borderRadius: "14px",
                  background: "#0A1221",
                  border: "1px solid #192D4A",
                  textAlign: "center",
                }}
              >
                <p
                  style={{
                    fontFamily: "JetBrains Mono, monospace",
                    fontSize: "34px",
                    fontWeight: 700,
                    letterSpacing: "-0.03em",
                    color: accent,
                    lineHeight: 1,
                    marginBottom: "8px",
                  }}
                >
                  {value}
                </p>
                <p style={{ fontSize: "13px", fontWeight: 600, color: "#A0B8D8", marginBottom: "4px" }}>{label}</p>
                <p style={{ fontSize: "11px", color: "#3D5888" }}>{sub}</p>
              </div>
            ))}
          </div>

          {/* Baseline comparison table */}
          <div
            style={{
              borderRadius: "14px",
              background: "#0A1221",
              border: "1px solid #192D4A",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                padding: "16px 20px",
                borderBottom: "1px solid #101E33",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
              }}
            >
              <p style={{ fontSize: "12px", fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase", color: "#5470A0" }}>
                Model Comparison — MAPE on M5 Dataset
              </p>
              <span
                style={{
                  fontSize: "10px",
                  padding: "2px 8px",
                  borderRadius: "6px",
                  background: "rgba(52,211,153,0.06)",
                  border: "1px solid rgba(52,211,153,0.2)",
                  color: "#34D399",
                  fontWeight: 600,
                }}
              >
                Lower is better
              </span>
            </div>
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid #101E33" }}>
                    {["Model", "MAPE", "RMSE", "Interval Coverage", "Notes"].map((h) => (
                      <th
                        key={h}
                        style={{
                          padding: "10px 20px",
                          textAlign: "left",
                          fontSize: "10px",
                          fontWeight: 700,
                          letterSpacing: "0.08em",
                          textTransform: "uppercase",
                          color: "#3D5888",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[
                    { model: "LightGBM (Demand-IQ)", mape: "< 10%", rmse: "Low", coverage: "≥ 78%", note: "Champion model — global + lag features", highlight: true },
                    { model: "Prophet", mape: "~14–18%", rmse: "Medium", coverage: "~65%", note: "Per-store, good seasonality — no cross-learning", highlight: false },
                    { model: "ARIMA (baseline)", mape: "~18–22%", rmse: "High", coverage: "~55%", note: "Industry baseline — no ML, per-series only", highlight: false },
                  ].map(({ model, mape, rmse, coverage, note, highlight }) => (
                    <tr
                      key={model}
                      style={{
                        borderBottom: "1px solid #0D1828",
                        background: highlight ? "rgba(56,189,248,0.03)" : "transparent",
                      }}
                    >
                      <td style={{ padding: "12px 20px" }}>
                        <span style={{ fontSize: "13px", fontWeight: highlight ? 700 : 400, color: highlight ? "#38BDF8" : "#7090BC" }}>
                          {model}
                        </span>
                        {highlight && (
                          <span
                            style={{
                              marginLeft: "8px",
                              fontSize: "9px",
                              padding: "1px 6px",
                              borderRadius: "4px",
                              background: "rgba(52,211,153,0.1)",
                              border: "1px solid rgba(52,211,153,0.25)",
                              color: "#34D399",
                              fontWeight: 700,
                            }}
                          >
                            CHAMPION
                          </span>
                        )}
                      </td>
                      <td style={{ padding: "12px 20px", fontFamily: "JetBrains Mono, monospace", fontSize: "13px", fontWeight: 600, color: highlight ? "#34D399" : "#5470A0" }}>
                        {mape}
                      </td>
                      <td style={{ padding: "12px 20px", fontSize: "12px", color: "#5470A0" }}>{rmse}</td>
                      <td style={{ padding: "12px 20px", fontFamily: "JetBrains Mono, monospace", fontSize: "12px", color: "#5470A0" }}>{coverage}</td>
                      <td style={{ padding: "12px 20px", fontSize: "11px", color: "#3D5888" }}>{note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Business impact translation */}
          <div
            style={{
              marginTop: "16px",
              padding: "20px 24px",
              borderRadius: "14px",
              background: "rgba(52,211,153,0.04)",
              border: "1px solid rgba(52,211,153,0.15)",
              display: "flex",
              gap: "32px",
              flexWrap: "wrap",
            }}
          >
            <div>
              <p style={{ fontSize: "11px", color: "#3D5888", marginBottom: "4px" }}>MAPE improvement vs ARIMA</p>
              <p style={{ fontSize: "20px", fontWeight: 700, color: "#34D399", fontFamily: "JetBrains Mono, monospace" }}>~50% reduction</p>
            </div>
            <div style={{ width: "1px", background: "#192D4A", flexShrink: 0 }} />
            <div>
              <p style={{ fontSize: "11px", color: "#3D5888", marginBottom: "4px" }}>Estimated stockout reduction per 1% MAPE improvement</p>
              <p style={{ fontSize: "20px", fontWeight: 700, color: "#34D399", fontFamily: "JetBrains Mono, monospace" }}>~15–20 fewer / store / week</p>
            </div>
            <div style={{ width: "1px", background: "#192D4A", flexShrink: 0 }} />
            <div>
              <p style={{ fontSize: "11px", color: "#3D5888", marginBottom: "4px" }}>Planner time saved per week</p>
              <p style={{ fontSize: "20px", fontWeight: 700, color: "#34D399", fontFamily: "JetBrains Mono, monospace" }}>Est. 8–12 hours</p>
            </div>
          </div>
        </section>

        {/* ── Responsible AI callout ───────────────────────────────────────────── */}
        <section
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "60px 24px",
            borderTop: "1px solid #101E33",
          }}
        >
          <div
            style={{
              padding: "36px",
              borderRadius: "16px",
              background: "linear-gradient(135deg, #0A1221 0%, #0D1828 100%)",
              border: "1px solid #192D4A",
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: "40px",
            }}
          >
            <div>
              <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#A5B4FC", marginBottom: "12px" }}>
                Responsible AI
              </p>
              <h3 style={{ fontSize: "24px", fontWeight: 800, letterSpacing: "-0.02em", lineHeight: 1.2, color: "#EBF4FF", margin: "0 0 16px" }}>
                Built with fairness, transparency, and human control at every layer.
              </h3>
              <p style={{ fontSize: "14px", color: "#7090BC", lineHeight: 1.7 }}>
                Every AI decision is logged to an immutable audit trail. Bias is monitored
                across stores and product categories. High-risk decisions always require human
                approval. The circuit breaker halts autonomous retraining if the model
                consistently fails — protecting your forecast quality automatically.
              </p>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              {[
                { icon: "🔍", title: "Full audit trail", desc: "Every agent decision stored with rationale, MAPE before/after, and OpenAI token usage." },
                { icon: "⚖️", title: "Fairness monitoring", desc: "Per-store and per-category MAPE disparity tracked. Alerts when one group is underserved." },
                { icon: "🛑", title: "Circuit breaker", desc: "Opens after 3 consecutive failed retrains. All decisions go to human review until reset." },
                { icon: "👤", title: "Human-in-the-loop", desc: "EXTERNAL_SHOCK and DATA_QUALITY diagnoses always route to planner approval." },
              ].map(({ icon, title, desc }) => (
                <div key={title} style={{ display: "flex", gap: "12px", alignItems: "flex-start" }}>
                  <span style={{ fontSize: "16px", flexShrink: 0, marginTop: "1px" }}>{icon}</span>
                  <div>
                    <p style={{ fontSize: "13px", fontWeight: 600, color: "#CDE0F2", marginBottom: "3px" }}>{title}</p>
                    <p style={{ fontSize: "12px", color: "#5470A0", lineHeight: 1.55 }}>{desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ── Demo / CTA ───────────────────────────────────────────────────────── */}
        <section
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            padding: "60px 24px 100px",
            borderTop: "1px solid #101E33",
          }}
        >
          <div
            style={{
              maxWidth: "680px",
              margin: "0 auto",
              textAlign: "center",
            }}
          >
            <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#38BDF8", marginBottom: "12px" }}>
              Try the Demo
            </p>
            <h2 style={{ fontSize: "30px", fontWeight: 800, letterSpacing: "-0.025em", lineHeight: 1.2, margin: "0 0 14px", color: "#EBF4FF" }}>
              See Demand-IQ in action — no setup required.
            </h2>
            <p style={{ fontSize: "15px", color: "#7090BC", lineHeight: 1.6, marginBottom: "36px" }}>
              Log in with the credentials below to explore live forecasts, agent decisions,
              the model registry, and the planner review queue.
            </p>

            {/* Credentials box */}
            <div
              style={{
                padding: "24px",
                borderRadius: "14px",
                background: "#0A1221",
                border: "1px solid #192D4A",
                marginBottom: "28px",
                textAlign: "left",
              }}
            >
              <p style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase", color: "#5470A0", marginBottom: "16px" }}>
                Demo Credentials
              </p>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" }}>
                {[
                  { role: "PLANNER", email: "planner@demandiq.com", password: "demo1234", color: "#38BDF8", desc: "Full access — forecasts, overrides, review queue, model rollback" },
                  { role: "ANALYST", email: "analyst@demandiq.com", password: "demo1234", color: "#A5B4FC", desc: "Read-only — forecasts, drift alerts, agent decisions, model registry" },
                ].map(({ role, email, password, color, desc }) => (
                  <div
                    key={role}
                    style={{
                      padding: "16px",
                      borderRadius: "10px",
                      background: "#080F1B",
                      border: "1px solid #192D4A",
                    }}
                  >
                    <span
                      style={{
                        display: "inline-block",
                        fontSize: "10px",
                        fontWeight: 700,
                        padding: "2px 8px",
                        borderRadius: "5px",
                        background: `${color}10`,
                        border: `1px solid ${color}25`,
                        color,
                        marginBottom: "10px",
                        letterSpacing: "0.06em",
                      }}
                    >
                      {role}
                    </span>
                    <div style={{ display: "flex", flexDirection: "column", gap: "6px", marginBottom: "10px" }}>
                      <div>
                        <p style={{ fontSize: "9px", color: "#3D5888", marginBottom: "2px", letterSpacing: "0.06em" }}>EMAIL</p>
                        <p style={{ fontSize: "12px", fontFamily: "JetBrains Mono, monospace", color: "#A0B8D8" }}>{email}</p>
                      </div>
                      <div>
                        <p style={{ fontSize: "9px", color: "#3D5888", marginBottom: "2px", letterSpacing: "0.06em" }}>PASSWORD</p>
                        <p style={{ fontSize: "12px", fontFamily: "JetBrains Mono, monospace", color: "#A0B8D8" }}>{password}</p>
                      </div>
                    </div>
                    <p style={{ fontSize: "11px", color: "#3D5888", lineHeight: 1.5 }}>{desc}</p>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={handleCTA}
              style={{
                padding: "14px 36px",
                borderRadius: "10px",
                border: "none",
                background: "linear-gradient(135deg, #0284C7, #38BDF8)",
                color: "white",
                fontSize: "16px",
                fontWeight: 700,
                cursor: "pointer",
                boxShadow: "0 0 32px rgba(56,189,248,0.4)",
                fontFamily: "Outfit, sans-serif",
                letterSpacing: "-0.01em",
                transition: "box-shadow 0.2s",
              }}
              onMouseEnter={(e) => ((e.currentTarget as HTMLButtonElement).style.boxShadow = "0 0 48px rgba(56,189,248,0.6)")}
              onMouseLeave={(e) => ((e.currentTarget as HTMLButtonElement).style.boxShadow = "0 0 32px rgba(56,189,248,0.4)")}
            >
              {token ? "Open Dashboard →" : "Open the Demo →"}
            </button>
          </div>
        </section>

        {/* ── Footer ───────────────────────────────────────────────────────────── */}
        <footer
          style={{
            borderTop: "1px solid #101E33",
            padding: "24px",
            textAlign: "center",
          }}
        >
          <p style={{ fontSize: "12px", color: "#213557" }}>
            Demand-IQ · Built on LangGraph, LightGBM, OpenAI gpt-4o-mini · M5 Forecasting Dataset ·
            {" "}<span style={{ color: "#3D5888" }}>Secure · Audited · Explainable</span>
          </p>
        </footer>
      </div>
    </div>
  );
}
