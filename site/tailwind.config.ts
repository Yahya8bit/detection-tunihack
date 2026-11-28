import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#1F6B45", hover: "#185737", deep: "#0F3D27", soft: "#E8F2EC" },
        gold: "#E3B24A",
        paper: "#FAFAF7", line: "#E7E5DF", ink: "#111827", muted: "#6B7280",
        allow: { DEFAULT: "#16A34A", text: "#15803D", soft: "#DCFCE7" },
        review: { DEFAULT: "#D97706", text: "#B45309", soft: "#FEF3C7" },
        block: { DEFAULT: "#DC2626", text: "#B91C1C", soft: "#FEE2E2" },
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"], mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"] },
      boxShadow: { card: "0 1px 2px rgba(17,24,39,.04), 0 8px 24px -8px rgba(17,24,39,.08)", lift: "0 2px 4px rgba(17,24,39,.05), 0 18px 40px -12px rgba(15,61,39,.22)" },
    },
  },
  plugins: [],
} satisfies Config;
