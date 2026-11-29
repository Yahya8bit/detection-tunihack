"use client";
import { Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

// Theme is set before paint by the inline script in layout.tsx; this only flips and persists it.
export default function ThemeToggle() {
  const [light, setLight] = useState(false);
  useEffect(() => setLight(document.documentElement.dataset.theme === "light"), []);
  const flip = () => {
    const next = light ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("theme", next); } catch { /* storage unavailable */ }
    setLight(!light);
  };
  return (
    <button onClick={flip} aria-label={light ? "Switch to dark mode" : "Switch to light mode"} className="grid h-10 w-10 place-items-center rounded-[10px] text-muted transition-colors hover:text-ink">
      {light ? <Moon size={18} /> : <Sun size={18} />}
    </button>
  );
}
