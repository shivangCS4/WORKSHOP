import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        forge: {
          bg: "#0B0D11",
          surface: "#11141B",
          panel: "#161A23",
          border: "#252B37",
          ink: "#E8EDF5",
          muted: "#9AA6B8",
          amber: "#F59E0B",
          emerald: "#10B981",
          crimson: "#EF4444",
          sky: "#38BDF8",
        },
      },
    },
  },
  plugins: [],
};

export default config;
