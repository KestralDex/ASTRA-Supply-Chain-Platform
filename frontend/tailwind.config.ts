import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        astra: {
          canvas: "#F8FAFC",
          card: "#FFFFFF",
          subtle: "#F1F5F9",
          line: "#E2E8F0",
          ink: "#0F172A",
          text: "#334155",
          muted: "#64748B",
          accent: "#2563EB",
          accentHover: "#1D4ED8",
          accentBg: "#EFF6FF",
          emerald: "#059669",
          emeraldBg: "#ECFDF5",
          amber: "#D97706",
          amberBg: "#FFFBEB",
          red: "#DC2626",
          redBg: "#FEF2F2",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
