import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class", '[data-theme="dark"]'],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "rgb(var(--vl-bg) / <alpha-value>)",
        surface: "rgb(var(--vl-surface) / <alpha-value>)",
        "surface-2": "rgb(var(--vl-surface-2) / <alpha-value>)",
        border: "rgb(var(--vl-border) / <alpha-value>)",
        cyan: {
          DEFAULT: "rgb(var(--vl-cyan) / <alpha-value>)",
        },
        emerald: {
          DEFAULT: "rgb(var(--vl-emerald) / <alpha-value>)",
        },
        violet: {
          DEFAULT: "rgb(var(--vl-violet) / <alpha-value>)",
        },
        amber: {
          DEFAULT: "rgb(var(--vl-amber) / <alpha-value>)",
        },
        danger: "rgb(var(--vl-danger) / <alpha-value>)",
        fg: "rgb(var(--vl-fg) / <alpha-value>)",
        muted: "rgb(var(--vl-muted) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "Segoe UI", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "Consolas", "monospace"],
      },
      boxShadow: {
        glow: "0 0 24px -4px rgb(var(--vl-cyan) / 0.35)",
        "glow-emerald": "0 0 24px -4px rgb(var(--vl-emerald) / 0.35)",
      },
      keyframes: {
        "beacon-pulse": {
          "0%, 100%": { opacity: "0.55", transform: "scale(0.94)" },
          "50%": { opacity: "1", transform: "scale(1)" },
        },
        "beacon-arc": {
          "0%, 100%": { opacity: "0.25" },
          "50%": { opacity: "1" },
        },
      },
      animation: {
        "beacon-pulse": "beacon-pulse 1.6s ease-in-out infinite",
        "beacon-arc": "beacon-arc 1.6s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
