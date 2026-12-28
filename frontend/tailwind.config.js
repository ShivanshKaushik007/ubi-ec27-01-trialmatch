/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--surface-canvas)",
        surface: "var(--surface-raised)",
        well: "var(--surface-well)",
        wash: "var(--surface-hover)",
        forest: "var(--surface-editorial)",
        "rule-soft": "var(--border-subtle)",
        rule: "var(--border-default)",
        "rule-strong": "var(--border-strong)",
        ink: {
          DEFAULT: "var(--ink-primary)",
          2: "var(--ink-secondary)",
          3: "var(--ink-muted)",
          "on-forest": "var(--ink-on-forest)",
          "on-forest-muted": "var(--ink-on-forest-muted)",
        },
        clinical: {
          DEFAULT: "var(--accent)",
          hover: "var(--accent-hover)",
          soft: "var(--accent-soft)",
        },
        positive: {
          DEFAULT: "var(--status-met)",
          soft: "var(--status-met-bg)",
        },
        caution: {
          DEFAULT: "var(--status-warn)",
          soft: "var(--status-warn-bg)",
        },
        critical: {
          DEFAULT: "var(--status-fail)",
          soft: "var(--status-fail-bg)",
        },
        "slate-blue": {
          DEFAULT: "var(--status-info)",
          soft: "var(--status-info-bg)",
        },
      },
      fontFamily: {
        display: ['"Fraunces"', "Georgia", '"Times New Roman"', "serif"],
        sans: ['"Plus Jakarta Sans"', "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        hairline: "0 1px 2px rgba(28, 35, 33, 0.04)",
        overlay: "0 12px 32px -8px rgba(28, 35, 33, 0.14), 0 2px 6px rgba(28, 35, 33, 0.05)",
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" },
        },
        "health-pulse": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.45" },
        },
      },
      animation: {
        shimmer: "shimmer 1.8s ease-in-out infinite",
        "health-pulse": "health-pulse 2.8s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
