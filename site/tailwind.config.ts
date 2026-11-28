import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#111111", alt: "#151515", panel: "#1C1C1C", inset: "#141414",
        ink: "#F5F5F5", muted: "#A1A1A1", faint: "#6B6B6B",
        brand: "#1F6B45", gold: "#E3B24A",
        allow: "#22C55E", review: "#F59E0B", block: "#EF4444",
      },
      fontFamily: {
        sans: ['"Inter Variable"', "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ['"Cal Sans"', '"Inter Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
