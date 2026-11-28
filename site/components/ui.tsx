"use client";
import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";

// SSR/no-JS renders content visible; animation only starts after mount.
function useAnimate() {
  const reduce = useReducedMotion();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return mounted && !reduce;
}

// Scroll-in reveal; renders static when the user prefers reduced motion.
export function Reveal({ children, delay = 0, className = "" }: { children: React.ReactNode; delay?: number; className?: string }) {
  if (!useAnimate()) return <div className={className}>{children}</div>;
  return (
    <motion.div className={className} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.6, delay, ease: "easeOut" }}>
      {children}
    </motion.div>
  );
}

// Floating panel that gently bobs (disabled for reduced motion).
export function Float({ children, className = "", amp = 8 }: { children: React.ReactNode; className?: string; amp?: number }) {
  if (!useAnimate()) return <div className={className}>{children}</div>;
  return (
    <motion.div className={className} animate={{ y: [0, -amp, 0] }} transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}>
      {children}
    </motion.div>
  );
}

export function Faq({ items }: { items: { q: string; a: string }[] }) {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <div className="divide-y divide-white/10 card px-6">
      {items.map((it, i) => (
        <div key={it.q}>
          <h3>
            <button className="flex w-full items-center justify-between gap-4 py-5 text-left text-base font-medium text-white"
              aria-expanded={open === i} aria-controls={`faq-${i}`} onClick={() => setOpen(open === i ? null : i)}>
              {it.q}
              <span aria-hidden className={`text-teal text-xl transition-transform ${open === i ? "rotate-45" : ""}`}>+</span>
            </button>
          </h3>
          <div id={`faq-${i}`} role="region" hidden={open !== i} className="pb-5 pr-8 leading-relaxed text-slate-300">{it.a}</div>
        </div>
      ))}
    </div>
  );
}
