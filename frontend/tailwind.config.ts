import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#060B17",
          900: "#0A1221",
          850: "#0D1828",
          800: "#101E33",
          750: "#14253D",
          700: "#192D4A",
          600: "#213557",
          500: "#2C4470",
          400: "#3D5888",
          300: "#5470A0",
          200: "#7090BC",
          100: "#A0B8D8",
          50:  "#CDE0F2",
        },
      },
      fontFamily: {
        sans: ["Outfit", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Menlo", "Consolas", "monospace"],
      },
      animation: {
        "fade-up":    "fadeUp 0.4s ease forwards",
        "slide-in-r": "slideInR 0.35s cubic-bezier(0.16,1,0.3,1) forwards",
        "glow-pulse": "glowPulse 2.5s ease-in-out infinite",
        "dot-blink":  "dotBlink 1.4s ease-in-out infinite",
        "spin-slow":  "spin 8s linear infinite",
      },
      keyframes: {
        fadeUp: {
          "0%":   { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        slideInR: {
          "0%":   { transform: "translateX(100%)", opacity: "0" },
          "100%": { transform: "translateX(0)",    opacity: "1" },
        },
        glowPulse: {
          "0%,100%": { boxShadow: "0 0 8px rgba(56,189,248,0.25)" },
          "50%":     { boxShadow: "0 0 22px rgba(56,189,248,0.55)" },
        },
        dotBlink: {
          "0%,80%,100%": { opacity: "0.2" },
          "40%":          { opacity: "1"   },
        },
      },
      boxShadow: {
        card:       "0 1px 3px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.04)",
        "card-glow":"0 0 0 1px rgba(56,189,248,0.25), 0 4px 20px rgba(0,0,0,0.5)",
        "glow-sky": "0 0 16px rgba(56,189,248,0.35)",
        "glow-violet":"0 0 16px rgba(129,140,248,0.35)",
        "glow-amber":"0 0 16px rgba(251,191,36,0.35)",
      },
    },
  },
  plugins: [],
} satisfies Config;
