import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "rgb(var(--color-canvas) / <alpha-value>)",
        surface: {
          DEFAULT: "rgb(var(--color-surface) / <alpha-value>)",
          muted: "rgb(var(--color-surface-muted) / <alpha-value>)",
          elevated: "rgb(var(--color-surface-elevated) / <alpha-value>)",
        },
        ink: {
          DEFAULT: "rgb(var(--color-ink) / <alpha-value>)",
          muted: "rgb(var(--color-ink-muted) / <alpha-value>)",
          subtle: "rgb(var(--color-ink-subtle) / <alpha-value>)",
        },
        line: "rgb(var(--color-line) / <alpha-value>)",
        navy: {
          950: "#060914",
          900: "#0b1121",
          800: "#111a31",
          700: "#1b2747",
        },
        brand: {
          violet: "rgb(var(--color-brand-violet) / <alpha-value>)",
          blue: "rgb(var(--color-brand-blue) / <alpha-value>)",
        },
        status: {
          ok: "rgb(var(--color-status-ok) / <alpha-value>)",
          warn: "rgb(var(--color-status-warn) / <alpha-value>)",
          error: "rgb(var(--color-status-error) / <alpha-value>)",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      borderRadius: {
        xl: "0.875rem",
        "2xl": "1.125rem",
      },
      boxShadow: {
        soft: "0 1px 2px rgba(6, 9, 20, 0.04), 0 8px 24px -12px rgba(6, 9, 20, 0.12)",
        glow: "0 0 0 1px rgba(124, 58, 237, 0.18), 0 16px 40px -20px rgba(37, 99, 235, 0.45)",
      },
    },
  },
  plugins: [],
};

export default config;
