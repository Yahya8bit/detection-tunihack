import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // theme-aware tokens: values live in globals.css (:root = dark, [data-theme=light] = light)
        bg: "rgb(var(--bg) / <alpha-value>)", alt: "rgb(var(--alt) / <alpha-value>)", panel: "rgb(var(--panel) / <alpha-value>)", inset: "rgb(var(--inset) / <alpha-value>)",
        ink: "rgb(var(--ink) / <alpha-value>)", muted: "rgb(var(--muted) / <alpha-value>)", line: "rgb(var(--line) / <alpha-value>)",
        redt: "rgb(var(--redt) / <alpha-value>)", blockt: "rgb(var(--blockt) / <alpha-value>)", allowt: "rgb(var(--allowt) / <alpha-value>)",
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
