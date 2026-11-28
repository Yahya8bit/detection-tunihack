"use strict";
/* Dependency-free SVG charts for the dashboard (no external libraries, CSP friendly).
   Colours come from CSS classes so both themes work; amounts are integer millimes. */

const SVG_NS = "http://www.w3.org/2000/svg";
const DECISION_KEYS = ["ACCEPT", "REVIEW", "REJECT", "NO_VERDICT"];
const DECISION_NAMES = { ACCEPT: "Accepted", REVIEW: "Review", REJECT: "Reject", NO_VERDICT: "No verdict" };

function svgEl(tag, attrs, ...children) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    node.setAttribute(k, v);
  }
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

/* ---------- shared tooltip ---------- */

let tipNode = null;

function showTip(x, y, lines) {
  if (!tipNode) {
    tipNode = document.createElement("div");
    tipNode.className = "chart-tip";
    tipNode.setAttribute("role", "tooltip");
    tipNode.hidden = true;
    document.body.append(tipNode);
  }
  tipNode.replaceChildren(...lines.map((l) => {
    const d = document.createElement("div");
    if (l.cls) d.className = l.cls;
    d.textContent = l.text;
    return d;
  }));
  tipNode.hidden = false;
  const box = tipNode.getBoundingClientRect();
  const pad = 14;
  let left = x + pad;
  if (left + box.width > window.innerWidth - 8) left = x - box.width - pad;
  let top = y + pad;
  if (top + box.height > window.innerHeight - 8) top = y - box.height - pad;
  tipNode.style.left = `${Math.max(8, left)}px`; // CSSOM assignment is allowed by our CSP
  tipNode.style.top = `${Math.max(8, top)}px`;
}

function hideTip() {
  if (tipNode) tipNode.hidden = true;
}

/* ---------- number helpers ---------- */

function compactTnd(millimes) {
  const v = millimes / 1000;
  const f = (n) => String(Math.round(n * 10) / 10).replace(".", ",");
  if (v >= 1e6) return `${f(v / 1e6)} M`;
  if (v >= 1e3) return `${f(v / 1e3)} k`;
  return f(v);
}

function niceScale(maxValue, ticks) {
  if (maxValue <= 0) return { max: 1, step: 1 };
  const raw = maxValue / ticks;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const norm = raw / mag;
  const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
  return { step, max: step * Math.ceil(maxValue / step - 1e-9) };
}

function shortDate(isoDate) {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}

/* ---------- stacked columns: value per day, split by engine decision ---------- */

function stackedColumns(days) {
  const W = 720, H = 350, L = 56, R = 12, T = 14, B = 36;
  const plotW = W - L - R, plotH = H - T - B;
  const totals = days.map((d) => DECISION_KEYS.reduce((sum, k) => sum + d[k], 0));
  const wrap = document.createElement("div");
  wrap.className = "chart-wrap";

  const maxTnd = Math.max(0, ...totals) / 1000;
  if (maxTnd === 0) {
    wrap.classList.add("empty");
    wrap.textContent = "No inspections in this period.";
    return wrap;
  }
  const { max, step } = niceScale(maxTnd, 4);
  const y = (tnd) => T + plotH - (tnd / max) * plotH;
  const svg = svgEl("svg", {
    class: "chart-svg", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Value inspected per day over the last ${days.length} days, split by engine decision. Total ${fmtTnd(totals.reduce((a, b) => a + b, 0))}.`,
  });

  for (let v = 0; v <= max + 1e-9; v += step) {
    svg.append(
      svgEl("line", { class: "grid-line", x1: L, x2: W - R, y1: y(v), y2: y(v) }),
      svgEl("text", { class: "ax-text", x: L - 8, y: y(v) + 4, "text-anchor": "end" }, compactTnd(v * 1000)));
  }

  const band = plotW / days.length;
  const barW = Math.min(34, band * 0.6);
  const labelEvery = Math.ceil(days.length / 7);

  days.forEach((d, i) => {
    const cx = L + band * i + band / 2;
    const g = svgEl("g", { class: "col" });
    const summary = `${shortDate(d.date)}: ${d.count} operation(s), ${fmtTnd(totals[i])}`;
    const hit = svgEl("rect", {
      class: "col-hit", x: L + band * i, y: T, width: band, height: plotH + B - 6, tabindex: "0", "aria-label": summary,
    });
    g.append(hit);

    let stack = 0;
    for (const k of DECISION_KEYS) {
      const v = d[k] / 1000;
      if (v <= 0) continue;
      const top = y(stack + v);
      g.append(svgEl("rect", { class: `seg-${k}`, x: cx - barW / 2, y: top, width: barW, height: Math.max(y(stack) - top, 1), rx: 2 }));
      stack += v;
    }
    if (i % labelEvery === 0) {
      svg.append(svgEl("text", { class: "ax-text", x: cx, y: H - 12, "text-anchor": "middle" }, shortDate(d.date)));
    }

    const lines = () => d.count === 0
      ? [{ text: shortDate(d.date), cls: "tip-title" }, { text: "No inspections", cls: "tip-muted" }]
      : [{ text: shortDate(d.date), cls: "tip-title" },
         ...DECISION_KEYS.filter((k) => d[k] > 0).map((k) => ({ text: `${DECISION_NAMES[k]}: ${fmtTnd(d[k])}` })),
         { text: `${d.count} operation${d.count === 1 ? "" : "s"} · ${fmtTnd(totals[i])}`, cls: "tip-muted" }];
    g.addEventListener("mousemove", (e) => showTip(e.clientX, e.clientY, lines()));
    g.addEventListener("mouseleave", hideTip);
    hit.addEventListener("focus", () => {
      const box = hit.getBoundingClientRect();
      showTip(box.left + box.width / 2, box.top + 40, lines());
    });
    hit.addEventListener("blur", hideTip);
    svg.append(g);
  });

  wrap.append(svg);
  return wrap;
}

/* ---------- donut: share of value by decision ---------- */

function donutChart(segments, centerTop, centerBottom) {
  const R = 72, STROKE = 28, C = 2 * Math.PI * R;
  const live = segments.filter((s) => s.value > 0);
  const total = live.reduce((sum, s) => sum + s.value, 0);
  const svg = svgEl("svg", {
    class: "donut-svg", viewBox: "0 0 200 200", role: "img",
    "aria-label": total > 0
      ? `Share of value by decision: ${live.map((s) => `${s.label} ${Math.round((s.value / total) * 100)}%`).join(", ")}.`
      : "No value inspected yet.",
  });
  svg.append(svgEl("circle", { class: "donut-track", cx: 100, cy: 100, r: R, fill: "none", "stroke-width": STROKE }));

  let offset = 0;
  for (const s of live) {
    const len = (s.value / total) * C;
    const gap = live.length > 1 ? 2 : 0;
    const seg = svgEl("circle", {
      class: `s-${s.key}`, cx: 100, cy: 100, r: R, fill: "none", "stroke-width": STROKE,
      "stroke-dasharray": `${Math.max(len - gap, 0.5)} ${C}`, "stroke-dashoffset": -offset,
      transform: "rotate(-90 100 100)",
    });
    const label = `${s.label}: ${s.tip}`;
    seg.addEventListener("mousemove", (e) => showTip(e.clientX, e.clientY, [{ text: label }]));
    seg.addEventListener("mouseleave", hideTip);
    svg.append(seg);
    offset += len;
  }
  svg.append(
    svgEl("text", { class: "donut-top", x: 100, y: 102, "text-anchor": "middle" }, centerTop),
    svgEl("text", { class: "donut-bottom", x: 100, y: 120, "text-anchor": "middle" }, centerBottom));
  return svg;
}
