import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./features/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Surface / canvas: calm light workspace.
        canvas: {
          DEFAULT: "#f6f8fa",
          subtle: "#eef1f5",
        },
        // Ink: default text and muted text on light surfaces.
        ink: {
          DEFAULT: "#0f172a",
          soft: "#334155",
          muted: "#64748b",
          faint: "#94a3b8",
        },
        // Deep navy/slate navigation surface.
        nav: {
          950: "#0b1322",
          900: "#101a2c",
          800: "#182538",
          700: "#223350",
        },
        // ENCOMM primary accent — emerald/teal.
        brand: {
          50: "#ecfdf5",
          100: "#d1fae5",
          200: "#a7f3d0",
          500: "#10b981",
          600: "#059669",
          700: "#047857",
          800: "#065f46",
        },
        // myDATA accents (used sparingly).
        mydata: {
          50: "#ecfeff",
          100: "#cffafe",
          600: "#0891b2",
          700: "#0e7490",
        },
        attention: {
          50: "#fffbeb",
          100: "#fef3c7",
          600: "#d97706",
          700: "#b45309",
          800: "#92400e",
        },
        danger: {
          50: "#fef2f2",
          100: "#fee2e2",
          500: "#ef4444",
          600: "#dc2626",
          700: "#b91c1c",
        },
      },
      fontFamily: {
        sans: [
          "var(--font-inter)",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      fontSize: {
        // Sensible, Greek-safe scale: never below 13px for body copy.
        "2xs": ["0.75rem", { lineHeight: "1.25rem" }],
        "3xs": ["0.6875rem", { lineHeight: "1.0625rem" }],
      },
      maxWidth: {
        content: "72rem",
      },
      boxShadow: {
        card: "0 1px 2px 0 rgb(15 23 42 / 0.05)",
        "card-hover": "0 2px 6px 0 rgb(15 23 42 / 0.08)",
        drawer: "-12px 0 40px 0 rgb(2 6 23 / 0.35)",
      },
      borderRadius: {
        card: "0.625rem",
      },
      transitionTimingFunction: {
        inout: "cubic-bezier(0.4, 0, 0.2, 1)",
      },
    },
  },
  plugins: [],
};

export default config;