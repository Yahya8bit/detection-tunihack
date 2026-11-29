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

/* ---------- 3D helpers (pure SVG: front face + side face + top face) ---------- */

const DEPTH_X = 9, DEPTH_Y = 6;

function poly(cls, pts) {
  return svgEl("polygon", { class: cls, points: pts.map((p) => p.join(",")).join(" ") });
}

/* One box. `top` draws the lighter top face (only the highest box of a stack needs it). */
function box(x, y, w, h, cls, withTop) {
  const dx = DEPTH_X, dy = DEPTH_Y;
  return svgEl("g", { class: `bx ${cls}` },
    poly("bx-s", [[x + w, y], [x + w + dx, y - dy], [x + w + dx, y + h - dy], [x + w, y + h]]),
    svgEl("rect", { class: "bx-f", x, y, width: w, height: Math.max(h, 0.5) }),
    withTop ? poly("bx-t", [[x, y], [x + dx, y - dy], [x + w + dx, y - dy], [x + w, y]]) : null);
}

function wireTip(group, hit, lines) {
  group.addEventListener("mousemove", (e) => showTip(e.clientX, e.clientY, lines()));
  group.addEventListener("mouseleave", hideTip);
  if (hit) {
    hit.addEventListener("focus", () => {
      const b = hit.getBoundingClientRect();
      showTip(b.left + b.width / 2, b.top + 40, lines());
    });
    hit.addEventListener("blur", hideTip);
  }
}

/* ---------- 3D stacked columns: value per day, split by engine decision ---------- */

function columns3D(days) {
  const W = 720, H = 350, L = 58, R = 10, T = 12, B = 36;
  const plotW = W - L - R - DEPTH_X, plotH = H - T - B - DEPTH_Y;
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
  const base = T + DEPTH_Y + plotH;                     // y of the floor, front edge
  const y = (tnd) => base - (tnd / max) * plotH;
  const svg = svgEl("svg", {
    class: "chart-svg", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Value inspected per day over the last ${days.length} days, split by engine decision. Total ${fmtTnd(totals.reduce((a, b) => a + b, 0))}.`,
  });

  /* back wall, side wall, floor */
  svg.append(
    svgEl("rect", { class: "wall", x: L + DEPTH_X, y: T, width: plotW, height: plotH }),
    poly("floor", [[L, base], [L + DEPTH_X, base - DEPTH_Y], [W - R, base - DEPTH_Y], [W - R - DEPTH_X, base]]));
  for (let v = 0; v <= max + 1e-9; v += step) {
    const yy = y(v);
    svg.append(
      svgEl("line", { class: "grid-line", x1: L, y1: yy, x2: L + DEPTH_X, y2: yy - DEPTH_Y }),
      svgEl("line", { class: "grid-line", x1: L + DEPTH_X, y1: yy - DEPTH_Y, x2: W - R, y2: yy - DEPTH_Y }),
      svgEl("text", { class: "ax-text", x: L - 8, y: yy + 4, "text-anchor": "end" }, compactTnd(v * 1000)));
  }

  const band = plotW / days.length;
  const barW = Math.min(30, band * 0.58);
  const every = Math.ceil(days.length / 7);
  days.forEach((d, i) => {
    const cx = L + band * i + band / 2 - barW / 2;
    const g = svgEl("g", { class: "col" });
    const hit = svgEl("rect", { class: "col-hit", x: L + band * i, y: T, width: band + DEPTH_X, height: plotH + DEPTH_Y + B - 8, tabindex: "0",
      "aria-label": `${shortDate(d.date)}: ${d.count} operation(s), ${fmtTnd(totals[i])}` });
    g.append(hit);
    const live = DECISION_KEYS.filter((k) => d[k] > 0);
    let stack = 0;
    live.forEach((k, idx) => {
      const v = d[k] / 1000;
      const top = y(stack + v);
      g.append(box(cx, top, barW, Math.max(y(stack) - top, 1), `bx-${k}`, idx === live.length - 1));
      stack += v;
    });
    if (i % every === 0) svg.append(svgEl("text", { class: "ax-text", x: cx + barW / 2, y: H - 12, "text-anchor": "middle" }, shortDate(d.date)));
    wireTip(g, hit, () => d.count === 0
      ? [{ text: shortDate(d.date), cls: "tip-title" }, { text: "No inspections", cls: "tip-muted" }]
      : [{ text: shortDate(d.date), cls: "tip-title" },
         ...live.map((k) => ({ text: `${DECISION_NAMES[k]}: ${fmtTnd(d[k])}` })),
         { text: `${d.count} operation${d.count === 1 ? "" : "s"} · ${fmtTnd(totals[i])}`, cls: "tip-muted" }]);
    svg.append(g);
  });
  wrap.append(svg);
  return wrap;
}

/* ---------- 3D donut: share of value by decision (tilted ring with thickness) ---------- */

function donut3D(segments, centerTop, centerBottom) {
  const R = 70, STROKE = 30, C = 2 * Math.PI * R, SQUASH = 0.56, THICK = 13;
  const live = segments.filter((s) => s.value > 0);
  const total = live.reduce((sum, s) => sum + s.value, 0);
  const svg = svgEl("svg", {
    class: "donut-svg", viewBox: "0 0 200 170", role: "img",
    "aria-label": total > 0
      ? `Share of value by decision: ${live.map((s) => `${s.label} ${Math.round((s.value / total) * 100)}%`).join(", ")}.`
      : "No value inspected yet.",
  });
  const CY = 78;
  const ring = (cls, dy, withTip) => {
    const g = svgEl("g", { transform: `translate(100 ${CY + dy}) scale(1 ${SQUASH}) rotate(-90)` });
    if (withTip) g.append(svgEl("circle", { class: "donut-track", r: R, fill: "none", "stroke-width": STROKE }));
    let offset = 0;
    for (const s of live) {
      const len = (s.value / total) * C;
      const gap = withTip && live.length > 1 ? 1.6 : 0;
      const seg = svgEl("circle", {
        class: `${cls}${s.key}`, r: R, fill: "none", "stroke-width": STROKE,
        "stroke-dasharray": `${Math.max(len - gap, 0.5)} ${C}`, "stroke-dashoffset": -offset,
      });
      if (withTip) wireTip(seg, null, () => [{ text: `${s.label}: ${s.tip}` }]);
      g.append(seg);
      offset += len;
    }
    return g;
  };
  for (let i = THICK; i >= 0.5; i -= 0.5) svg.append(ring("sd-", i, false));   // side wall: darker copies stacked downwards
  svg.append(ring("s-", 0, true));
  svg.append(
    svgEl("text", { class: "donut-top", x: 100, y: CY + 2, "text-anchor": "middle" }, centerTop),
    svgEl("text", { class: "donut-bottom", x: 100, y: CY + 17, "text-anchor": "middle" }, centerBottom));
  return svg;
}

/* ---------- area chart: operations per day, passed vs flagged ---------- */

let gradientSeq = 0;

function smoothPath(pts) {
  if (pts.length < 2) return "";
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += ` C${c1[0].toFixed(1)},${c1[1].toFixed(1)} ${c2[0].toFixed(1)},${c2[1].toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
  }
  return d;
}

function areaChart(days) {
  const W = 420, H = 230, L = 34, R = 12, T = 14, B = 30;
  const series = [
    { key: "flagged", name: "Flagged", cls: "ar-flag", get: (d) => d.REVIEW + d.REJECT + d.NO_VERDICT },
    { key: "passed", name: "Passed", cls: "ar-pass", get: (d) => d.ACCEPT },
  ];
  const maxV = Math.max(0, ...days.map((d) => d.count));
  const wrap = document.createElement("div");
  wrap.className = "chart-wrap";
  if (maxV === 0) { wrap.classList.add("empty"); wrap.textContent = "No operations in this period."; return wrap; }
  const { max, step } = niceScale(maxV, 4);
  const plotW = W - L - R, plotH = H - T - B;
  const x = (i) => L + (days.length === 1 ? plotW / 2 : (plotW * i) / (days.length - 1));
  const y = (v) => T + plotH - (v / max) * plotH;
  const svg = svgEl("svg", { class: "chart-svg sm", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Operations per day over the last ${days.length} days, passed versus flagged.` });
  const defs = svgEl("defs");
  const ids = {};
  for (const s of series) {
    ids[s.key] = `ag${++gradientSeq}`;
    defs.append(svgEl("linearGradient", { id: ids[s.key], x1: 0, y1: 0, x2: 0, y2: 1 },
      svgEl("stop", { class: `${s.cls}-g0`, offset: "0%" }), svgEl("stop", { class: `${s.cls}-g1`, offset: "100%" })));
  }
  svg.append(defs);
  for (let v = 0; v <= max + 1e-9; v += step) {
    svg.append(svgEl("line", { class: "grid-line", x1: L, x2: W - R, y1: y(v), y2: y(v) }),
      svgEl("text", { class: "ax-text", x: L - 6, y: y(v) + 4, "text-anchor": "end" }, String(v)));
  }
  for (const s of series) {
    const pts = days.map((d, i) => [x(i), y(s.get(d))]);
    const line = smoothPath(pts);
    if (pts.length > 1) {
      svg.append(svgEl("path", { d: `${line} L${x(days.length - 1)},${y(0)} L${x(0)},${y(0)} Z`, fill: `url(#${ids[s.key]})`, class: "ar-fill" }),
        svgEl("path", { d: line, class: `ar-line ${s.cls}`, fill: "none" }));
    }
  }
  const every = Math.ceil(days.length / 5);
  days.forEach((d, i) => {
    if (i % every === 0) svg.append(svgEl("text", { class: "ax-text", x: x(i), y: H - 10, "text-anchor": "middle" }, shortDate(d.date)));
    const g = svgEl("g", { class: "pt" });
    const hit = svgEl("rect", { class: "col-hit", x: x(i) - plotW / days.length / 2, y: T, width: plotW / days.length, height: plotH + 6, tabindex: "0",
      "aria-label": `${shortDate(d.date)}: ${d.count} operation(s)` });
    g.append(hit);
    for (const s of series) if (s.get(d) > 0) g.append(svgEl("circle", { class: `ar-dot ${s.cls}`, cx: x(i), cy: y(s.get(d)), r: 3.4 }));
    wireTip(g, hit, () => [{ text: shortDate(d.date), cls: "tip-title" },
      ...series.map((s) => ({ text: `${s.name}: ${s.get(d)}` })), { text: `${d.count} total`, cls: "tip-muted" }]);
    svg.append(g);
  });
  wrap.append(svg);
  return wrap;
}

/* ---------- horizontal 3D bars ---------- */

function bars3D(items, opts) {
  const wide = !!(opts && opts.wide);
  const rows = items.filter((it) => it && it.value >= 0);
  const wrap = document.createElement("div");
  wrap.className = "chart-wrap";
  if (!rows.length || Math.max(...rows.map((r) => r.value)) === 0) {
    wrap.classList.add("empty"); wrap.textContent = "Nothing to show yet."; return wrap;
  }
  const W = wide ? 620 : 420, L = wide ? 214 : 138, R = wide ? 60 : 58, ROW = wide ? 40 : 38, T = 8, BAR = wide ? 20 : 20;
  const maxChars = Math.floor((L - 14) / (wide ? 7.2 : 7.6));
  const H = T + rows.length * ROW + DEPTH_Y + 4;
  const maxV = Math.max(...rows.map((r) => r.value));
  const plotW = W - L - R - DEPTH_X;
  const svg = svgEl("svg", { class: `chart-svg bars3d ${wide ? "" : "sm"}`, viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": rows.map((r) => `${r.label} ${r.text}`).join(", ") });
  rows.forEach((r, i) => {
    const yy = T + DEPTH_Y + i * ROW;
    const w = Math.max((r.value / maxV) * plotW, r.value > 0 ? 4 : 0);
    const g = svgEl("g", { class: "hbar" });
    g.append(
      svgEl("rect", { class: "hbar-hit", x: 0, y: yy - DEPTH_Y - 4, width: W, height: ROW }),
      svgEl("rect", { class: "hbar-track", x: L, y: yy, width: plotW, height: BAR, rx: 2 }),
      svgEl("text", { class: "ax-text lab", x: L - 10, y: yy + BAR / 2 + 4, "text-anchor": "end" }, r.label.length > maxChars ? `${r.label.slice(0, maxChars - 1)}…` : r.label),
      w > 0 ? box(L, yy, w, BAR, r.tone || "bx-green", true) : null,
      svgEl("text", { class: "val-text", x: L + w + DEPTH_X + 8, y: yy + BAR / 2 + 4 }, r.text));
    wireTip(g, null, () => [{ text: r.label, cls: "tip-title" }, { text: r.tip || r.text }]);
    svg.append(g);
  });
  wrap.append(svg);
  return wrap;
}

/* ---------- tiny sparkline for KPI cards ---------- */

function sparkline(values, tone) {
  const W = 120, H = 34, P = 3;
  const max = Math.max(...values, 0);
  const svg = svgEl("svg", { class: `spark spark-${tone}`, viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true", focusable: "false" });
  if (max === 0 || values.length < 2) { svg.append(svgEl("line", { class: "spark-line", x1: P, x2: W - P, y1: H - P, y2: H - P })); return svg; }
  const pts = values.map((v, i) => [P + ((W - 2 * P) * i) / (values.length - 1), H - P - (v / max) * (H - 2 * P)]);
  const d = smoothPath(pts);
  svg.append(svgEl("path", { class: "spark-area", d: `${d} L${W - P},${H - P} L${P},${H - P} Z` }), svgEl("path", { class: "spark-line", d, fill: "none" }));
  return svg;
}
