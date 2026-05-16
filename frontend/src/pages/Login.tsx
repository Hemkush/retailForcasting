import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import { apiClient } from "../lib/axios";
import { useAuthStore } from "../store/authStore";
import type { Token } from "../types/api";

const schema = z.object({
  email:    z.string().email("Invalid email"),
  password: z.string().min(1, "Password required"),
});
type FormData = z.infer<typeof schema>;

function parseJwt(token: string): Record<string, unknown> {
  try {
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(base64));
  } catch {
    return {};
  }
}

export default function Login() {
  const navigate = useNavigate();
  const login    = useAuthStore((s) => s.login);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  const onSubmit = async (data: FormData) => {
    try {
      const res     = await apiClient.post<Token>("/api/v1/auth/login", data);
      const payload = parseJwt(res.data.access_token);
      login(res.data.access_token, {
        id:    (payload.sub  as string) ?? "",
        email: data.email,
        role:  (payload.role as string) ?? "ANALYST",
      });
      navigate("/dashboard");
    } catch {
      setError("root", { message: "Invalid email or password" });
    }
  };

  return (
    <div
      className="min-h-screen flex items-center justify-center relative overflow-hidden"
      style={{ background: "#060B17" }}
    >
      {/* Animated grid background */}
      <div
        className="absolute inset-0 pointer-events-none"
        style={{
          backgroundImage:
            "linear-gradient(rgba(56,189,248,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(56,189,248,0.04) 1px, transparent 1px)",
          backgroundSize: "40px 40px",
        }}
      />

      {/* Glow blob */}
      <div
        className="absolute pointer-events-none"
        style={{
          width: "600px",
          height: "600px",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          background: "radial-gradient(ellipse, rgba(56,189,248,0.06) 0%, transparent 70%)",
          borderRadius: "50%",
        }}
      />

      {/* Card */}
      <div
        className="relative w-full max-w-sm mx-4 animate-fade-up"
        style={{
          background: "#0A1221",
          border: "1px solid #192D4A",
          borderRadius: "16px",
          boxShadow: "0 0 0 1px rgba(56,189,248,0.08), 0 24px 60px rgba(0,0,0,0.7)",
          padding: "32px",
        }}
      >
        {/* Logo mark */}
        <div className="flex items-center gap-3 mb-8">
          <div
            style={{
              width: "40px",
              height: "40px",
              borderRadius: "10px",
              background: "linear-gradient(135deg, #0284C7, #38BDF8)",
              boxShadow: "0 0 20px rgba(56,189,248,0.5)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
              <path d="M2 14L6 8L10 11L15 4" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="15" cy="4" r="2" fill="white" />
            </svg>
          </div>
          <div>
            <h1 style={{ color: "#EBF4FF", fontSize: "18px", fontWeight: 700, lineHeight: 1 }}>
              Demand-IQ
            </h1>
            <p style={{ color: "#3D5888", fontSize: "11px", marginTop: "3px" }}>
              Autonomous Intelligence Platform
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {/* Email */}
          <div>
            <label
              style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em",
                textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}
            >
              Email
            </label>
            <input
              {...register("email")}
              type="email"
              autoComplete="email"
              style={{
                width: "100%",
                padding: "9px 12px",
                borderRadius: "8px",
                border: "1px solid #192D4A",
                background: "#0D1828",
                color: "#CDE0F2",
                fontSize: "14px",
                fontFamily: "Outfit, sans-serif",
                transition: "border-color 0.15s, box-shadow 0.15s",
              }}
            />
            {errors.email && (
              <p style={{ color: "#F87171", fontSize: "11px", marginTop: "4px" }}>{errors.email.message}</p>
            )}
          </div>

          {/* Password */}
          <div>
            <label
              style={{ display: "block", fontSize: "11px", fontWeight: 600, letterSpacing: "0.08em",
                textTransform: "uppercase", color: "#5470A0", marginBottom: "6px" }}
            >
              Password
            </label>
            <input
              {...register("password")}
              type="password"
              autoComplete="current-password"
              style={{
                width: "100%",
                padding: "9px 12px",
                borderRadius: "8px",
                border: "1px solid #192D4A",
                background: "#0D1828",
                color: "#CDE0F2",
                fontSize: "14px",
                fontFamily: "Outfit, sans-serif",
                transition: "border-color 0.15s, box-shadow 0.15s",
              }}
            />
            {errors.password && (
              <p style={{ color: "#F87171", fontSize: "11px", marginTop: "4px" }}>{errors.password.message}</p>
            )}
          </div>

          {/* Root error */}
          {errors.root && (
            <div
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                background: "rgba(239,68,68,0.08)",
                border: "1px solid rgba(239,68,68,0.2)",
              }}
            >
              <p style={{ color: "#F87171", fontSize: "13px" }}>{errors.root.message}</p>
            </div>
          )}

          {/* Submit */}
          <button
            type="submit"
            disabled={isSubmitting}
            style={{
              width: "100%",
              padding: "10px",
              borderRadius: "8px",
              border: "none",
              background: isSubmitting
                ? "#213557"
                : "linear-gradient(135deg, #0284C7, #38BDF8)",
              color: "white",
              fontSize: "14px",
              fontWeight: 600,
              fontFamily: "Outfit, sans-serif",
              cursor: isSubmitting ? "not-allowed" : "pointer",
              boxShadow: isSubmitting ? "none" : "0 0 16px rgba(56,189,248,0.3)",
              transition: "all 0.15s ease",
              marginTop: "4px",
            }}
          >
            {isSubmitting ? "Authenticating…" : "Sign in →"}
          </button>
        </form>

        {/* Footer note */}
        <p style={{ textAlign: "center", fontSize: "11px", color: "#3D5888", marginTop: "20px" }}>
          Secure · Encrypted · Audited
        </p>
      </div>
    </div>
  );
}
