"use client";
import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";

// SSR/no-JS renders content visible; animation only starts after mount and never under reduced motion.
function useAnimate() {
  const reduce = useReducedMotion();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return mounted && !reduce;
}

export function Reveal({ children, delay = 0, className = "" }: { children: React.ReactNode; delay?: number; className?: string }) {
  if (!useAnimate()) return <div className={className}>{children}</div>;
  return (
    <motion.div className={className} initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.6, delay, ease: "easeOut" }}>
      {children}
    </motion.div>
  );
}

// Card with hover lift.
export function Lift({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  if (!useAnimate()) return <div className={`card ${className}`}>{children}</div>;
  return <motion.div className={`card ${className}`} whileHover={{ y: -4, boxShadow: "0 2px 4px rgba(17,24,39,.05), 0 18px 40px -12px rgba(15,61,39,.22)" }} transition={{ duration: 0.2 }}>{children}</motion.div>;
}

export function Marquee({ items }: { items: string[] }) {
  const animate = useAnimate();
  const row = (k: string) => (
    <div key={k} className="flex shrink-0 items-center gap-10 pr-10" aria-hidden={k === "b"}>
      {items.map((t) => (
        <span key={t} className="flex items-center gap-10 whitespace-nowrap text-[15px] font-medium text-ink/80">
          {t}<span aria-hidden className="h-1.5 w-1.5 rounded-full bg-gold" />
        </span>
      ))}
    </div>
  );
  return (
    <div className="overflow-hidden" style={{ maskImage: "linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent)" }}>
      <motion.div className="flex w-max" animate={animate ? { x: ["0%", "-50%"] } : undefined} transition={{ duration: 40, repeat: Infinity, ease: "linear" }}>
        {row("a")}{row("b")}
      </motion.div>
    </div>
  );
}

// Animated connector (dot travels along a line); rotates to vertical on small screens.
export function Connector() {
  const animate = useAnimate();
  return (
    <div className="flex h-8 w-16 shrink-0 items-center justify-center rotate-90 lg:rotate-0" aria-hidden>
      <div className="relative h-0.5 w-full rounded bg-brand/25">
        <motion.span className="absolute -top-[3px] h-2 w-2 rounded-full bg-brand" initial={{ left: "0%" }}
          animate={animate ? { left: ["0%", "88%"] } : { left: "44%" }} transition={{ duration: 1.8, repeat: Infinity, ease: "easeInOut" }} />
      </div>
    </div>
  );
}

export function Faq({ items }: { items: { q: string; a: string }[] }) {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <div className="card divide-y divide-line px-6">
      {items.map((it, i) => (
        <div key={it.q}>
          <h3>
            <button className="flex w-full items-center justify-between gap-4 py-5 text-left text-base font-medium text-ink"
              aria-expanded={open === i} aria-controls={`faq-${i}`} onClick={() => setOpen(open === i ? null : i)}>
              {it.q}
              <span aria-hidden className={`text-xl text-brand transition-transform ${open === i ? "rotate-45" : ""}`}>+</span>
            </button>
          </h3>
          <div id={`faq-${i}`} role="region" hidden={open !== i} className="pb-5 pr-8 leading-relaxed text-muted">{it.a}</div>
        </div>
      ))}
    </div>
  );
}

// Staggered fade-in used by the hero feed.
export function Step({ i, children }: { i: number; children: React.ReactNode }) {
  if (!useAnimate()) return <div>{children}</div>;
  return <motion.div initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.4 + i * 0.35, duration: 0.45 }}>{children}</motion.div>;
}
