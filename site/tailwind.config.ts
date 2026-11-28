import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 950: "#060b18", 900: "#0a1226", 800: "#0f1b36", 700: "#16264a" },
        teal: { DEFAULT: "#2dd4bf", dim: "#14b8a6" },
        block: "#f87171", review: "#fbbf24", allow: "#4ade80",
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"], mono: ["ui-monospace", "SFMono-Regular", "monospace"] },
    },
  },
  plugins: [],
} satisfies Config;
