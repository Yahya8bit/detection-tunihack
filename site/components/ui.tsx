"use client";
import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";

// SSR/no-JS renders content visible; animation only starts after mount and never under reduced motion.
export function useAnimate() {
  const reduce = useReducedMotion();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return mounted && !reduce;
}

export function Reveal({ children, delay = 0, className = "" }: { children: React.ReactNode; delay?: number; className?: string }) {
  if (!useAnimate()) return <div className={className}>{children}</div>;
  return (
    <motion.div className={className} initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.55, delay, ease: "easeOut" }}>
      {children}
    </motion.div>
  );
}

export function Faq({ items }: { items: { q: string; a: React.ReactNode }[] }) {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <div className="panel divide-y divide-line px-6">
      {items.map((it, i) => (
        <div key={it.q}>
          <h3>
            <button className="flex w-full items-center justify-between gap-4 py-5 text-left text-[17px] font-medium"
              aria-expanded={open === i} aria-controls={`faq-${i}`} onClick={() => setOpen(open === i ? null : i)}>
              {it.q}
              <span aria-hidden className={`text-xl text-muted transition-transform ${open === i ? "rotate-45" : ""}`}>+</span>
            </button>
          </h3>
          <div id={`faq-${i}`} role="region" hidden={open !== i} className="pb-5 pr-8 leading-relaxed text-muted">{it.a}</div>
        </div>
      ))}
    </div>
  );
}

// Staggered fade-in for timeline steps.
export function Step({ i, children }: { i: number; children: React.ReactNode }) {
  if (!useAnimate()) return <div>{children}</div>;
  return <motion.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.3 + i * 0.3, duration: 0.4 }}>{children}</motion.div>;
}
