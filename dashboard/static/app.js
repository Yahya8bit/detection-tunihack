"use strict";

const view = document.getElementById("view");
let renderToken = 0;

/* ---------- helpers (all text goes through text nodes, never innerHTML) ---------- */

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

/* replace the page content; null/false entries are skipped instead of printed as text */
function show(...nodes) {
  view.replaceChildren(...nodes.flat(Infinity).filter(Boolean));
  view.classList.remove("page-fade");
  void view.offsetWidth; // restart the fade-in animation
  view.classList.add("page-fade");
}

async function api(path, opts) {
  const res = await fetch(path, opts);
  let body = null;
  try { body = await res.json(); } catch (_) { /* no JSON body */ }
  if (!res.ok) {
    let msg = (body && body.detail) || `Request failed (${res.status})`;
    if (Array.isArray(msg)) msg = msg.map((m) => m.msg).join("; ");
    const err = new Error(msg);
    err.fields = (body && body.errors) || null; // per-field messages from server-side validation
    throw err;
  }
  return body;
}

function badge(value, label) {
  const cls = String(value).replace(/[^A-Za-z_]/g, "");
  return el("span", { class: `badge b-${cls}` }, label || DECISION_LABEL[value] || String(value).replace(/_/g, " "));
}

const DECISION_LABEL = { ACCEPT: "ALLOW", REJECT: "BLOCK" }; // the engine's names; the dashboard keeps its own badge classes
const SOURCE_LABEL = { agent: "Agent", manual: "Manual" };
const REVIEW_LABEL = { pending: "Pending review", approved: "Approved", rejected: "Rejected", not_required: "No review needed", blocked: "Blocked, no payment" };
const sourceBadge = (s) => badge(s, SOURCE_LABEL[s] || s);
const reviewBadge = (s) => badge(s, REVIEW_LABEL[s] || s);

function fmtTime(iso) {
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString();
}

const NUMBER_FORMAT = (() => {
  const opts = { minimumFractionDigits: 3, maximumFractionDigits: 3 };
  try { return new Intl.NumberFormat("fr-TN", opts); } catch (_) { return new Intl.NumberFormat("en", opts); }
})();

/* amounts are integer millimes (1 TND = 1000 millimes) */
function fmtTnd(millimes) {
  return millimes ? `${NUMBER_FORMAT.format(millimes / 1000)} TND` : "0 TND";
}
function fmtAmount(millimes) {
  return millimes === null || millimes === undefined ? "n/a" : fmtTnd(millimes);
}

function pretty(value) {
  return typeof value === "string" ? value : JSON.stringify(value, null, 2);
}

function message(kind, text) {
  return el("div", { class: `msg ${kind}`, role: kind === "err" ? "alert" : "status" }, text);
}

function kv(key, value) {
  return el("div", { class: "row" }, el("div", { class: "k" }, key), el("div", null, value));
}

function opSummary(rec) {
  const op = (rec.request || {}).requested_operation || {};
  return (op.type || "").replace(/_/g, " ");
}

function opAmount(rec) {
  return ((rec.request || {}).requested_operation || {}).amount_millimes;
}

function getReviewer() {
  try { return localStorage.getItem("tunance_reviewer") || ""; } catch (_) { return ""; }
}
function saveReviewer(name) {
  try { localStorage.setItem("tunance_reviewer", name); } catch (_) { /* storage unavailable */ }
  paintUser();
}
function paintUser() {
  const name = getReviewer().trim();
  document.getElementById("user-name").textContent = name || "Reviewer";
  document.getElementById("user-avatar").textContent = (name || "R").charAt(0).toUpperCase();
}

/* ---------- chrome: icons, theme, mobile menu, pending counters ---------- */

function paintIcons(root) {
  root.querySelectorAll("[data-icon]").forEach((n) => {
    n.replaceChildren(icon(n.dataset.icon, Number(n.dataset.size) || 18));
  });
}

function setupTheme() {
  const btn = document.getElementById("theme-btn");
  const root = document.documentElement;
  function paint() {
    const dark = root.getAttribute("data-theme") !== "light";
    btn.replaceChildren(icon(dark ? "sun" : "moon", 20));
    btn.setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
    btn.title = dark ? "Light theme" : "Dark theme";
  }
  btn.addEventListener("click", () => {
    const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("tunance_theme", next); } catch (_) { /* storage unavailable */ }
    paint();
  });
  paint();
}

function setupMenu() {
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("backdrop");
  const btn = document.getElementById("menu-btn");
  function setOpen(open) {
    sidebar.classList.toggle("open", open);
    backdrop.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
  }
  btn.addEventListener("click", () => setOpen(!sidebar.classList.contains("open")));
  backdrop.addEventListener("click", () => setOpen(false));
  window.addEventListener("hashchange", () => setOpen(false));
}

let appInfo = { demo: false };

function setupSidebar() {
  const app = document.querySelector(".app");
  const btn = document.getElementById("collapse-btn");
  function paint() {
    const collapsed = app.classList.contains("collapsed");
    btn.replaceChildren(icon(collapsed ? "panel-left-open" : "panel-left-close", 20));
    const label = collapsed ? "Expand sidebar" : "Collapse sidebar";
    btn.setAttribute("aria-label", label);
    btn.title = label;
  }
  try { if (localStorage.getItem("tunance_sidebar") === "collapsed") app.classList.add("collapsed"); } catch (_) { /* ignore */ }
  btn.addEventListener("click", () => {
    app.classList.toggle("collapsed");
    try { localStorage.setItem("tunance_sidebar", app.classList.contains("collapsed") ? "collapsed" : "open"); } catch (_) { /* ignore */ }
    paint();
  });
  paint();
  paintUser();
}

async function refreshEngineStatus() {
  const dot = document.getElementById("status-dot");
  const title = document.getElementById("status-title");
  const sub = document.getElementById("status-sub");
  try {
    const h = await api("/api/health");
    appInfo = h;
    dot.dataset.state = "ok";
    title.textContent = "Engine online";
    sub.textContent = `${h.workers} workers · live inspection`;
    document.getElementById("nav-demo").hidden = !h.demo;
  } catch (_) {
    dot.dataset.state = "down";
    title.textContent = "Engine unreachable";
    sub.textContent = "Do not execute anything";
  }
}

async function refreshPending() {
  try {
    const stats = await api("/api/stats");
    const n = stats.by_review_status.pending;
    for (const id of ["nav-pending", "bell-count"]) {
      const node = document.getElementById(id);
      node.textContent = String(n);
      node.hidden = n === 0;
    }
  } catch (_) { /* counters are optional */ }
}

/* ---------- overview ---------- */

function kpi({ tone, iconName, label, value, sub, spark }) {
  return el("div", { class: "surface-card kpi", "data-tone": tone },
    el("div", { class: "kpi-top" },
      el("span", { class: "kpi-label" }, label),
      el("span", { class: "kpi-chip" }, icon(iconName, 22))),
    el("div", { class: "kpi-value" }, value),
    el("div", { class: "kpi-bottom" }, el("div", { class: "card-subtext" }, sub), spark ? sparkline(spark, tone) : null));
}

function barRow(label, valueText, pct, cls) {
  const fill = el("div", { class: `bar-fill ${cls || ""}` });
  fill.style.width = `${pct > 0 ? Math.max(pct, 2) : 0}%`; // CSSOM assignment is allowed by our CSP
  return el("div", { class: "bar-row" },
    el("div", null, label), el("div", { class: "bar" }, fill), el("div", { class: "bar-val" }, valueText));
}

function chartLegend() {
  return el("div", { class: "legend" }, DECISION_KEYS.map((k) =>
    el("span", { class: "legend-item" }, el("span", { class: `swatch sw-${k}` }), DECISION_NAMES[k])));
}

const prettyCategory = (c) => c.replace(/_/g, " ").replace(/^./, (m) => m.toUpperCase());

async function renderOverview(token) {
  const [stats, trend, all, pending] = await Promise.all([
    api("/api/stats"),
    api("/api/trends?days=14"),
    api("/api/inspections?limit=200"),
    api("/api/inspections?view=pending&limit=5"),
  ]);
  if (token !== renderToken) return;
  const dec = stats.by_decision;
  const money = stats.amount_millimes_by_decision;
  const byReview = stats.amount_millimes_by_review_status;
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

  /* charts first */
  const totalValue = DECISION_KEYS.reduce((sum, k) => sum + money[k], 0);
  const hero = el("div", { class: "grid-hero" },
    el("div", { class: "surface-card" },
      el("div", { class: "card-head" },
        el("div", null, el("h2", null, "Value inspected per day"), el("p", { class: "card-subtext" }, "Last 14 days · TND, by engine decision")),
        chartLegend()),
      columns3D(trend)),
    el("div", { class: "surface-card" },
      el("h2", null, "Decision mix"),
      el("p", { class: "card-subtext" }, "Share of value inspected"),
      donut3D(
        DECISION_KEYS.map((k) => ({ key: k, label: DECISION_NAMES[k], value: money[k], tip: `${fmtTnd(money[k])} · ${dec[k]}` })),
        compactTnd(totalValue), "TND inspected"),
      el("div", { class: "legend-list" }, DECISION_KEYS.map((k) =>
        el("div", { class: "legend-row" },
          el("span", { class: `swatch sw-${k}` }), DECISION_NAMES[k],
          el("span", { class: "num" }, `${fmtTnd(money[k])} · ${dec[k]}`))))));

  const tiles = el("div", { class: "kpi-grid" },
    kpi({ tone: "gold", iconName: "wallet", label: "Value under review", value: fmtTnd(byReview.pending),
      sub: `${plural(stats.by_review_status.pending, "operation")} waiting for a human`, spark: trend.map((d) => d.REVIEW) }),
    kpi({ tone: "red", iconName: "shield-alert", label: "Value flagged REJECT", value: fmtTnd(money.REJECT),
      sub: `${plural(dec.REJECT, "operation")} broke a mandatory policy`, spark: trend.map((d) => d.REJECT) }),
    kpi({ tone: "green", iconName: "banknote", label: "Value accepted", value: fmtTnd(money.ACCEPT),
      sub: `${plural(dec.ACCEPT, "operation")} passed all checks`, spark: trend.map((d) => d.ACCEPT) }),
    kpi({ tone: "slate", iconName: "coins", label: "Stopped by reviewers", value: fmtTnd(byReview.rejected),
      sub: `${stats.by_review_status.rejected} rejected · ${stats.by_review_status.approved} approved by humans`, spark: trend.map((d) => d.count) }));

  /* aggregates computed from the stored inspections */
  const counts = {};
  const byOp = {};
  for (const rec of all) {
    for (const w of (rec.diagnostic && rec.diagnostic.workers) || []) {
      for (const f of w.findings || []) counts[f.category] = (counts[f.category] || 0) + 1;
    }
    const op = rec.request.requested_operation || {};
    const slot = byOp[op.type] || (byOp[op.type] = { n: 0, millimes: 0, flagged: 0 });
    slot.n += 1;
    slot.millimes += op.amount_millimes || 0;
    if (rec.decision !== "ACCEPT") slot.flagged += 1;
  }
  const total = stats.total;
  const flagged = dec.REVIEW + dec.REJECT + dec.NO_VERDICT;
  const flagRate = total ? Math.round((flagged / total) * 100) : 0;
  const reviewed = stats.by_review_status.approved + stats.by_review_status.rejected;
  const avg = total ? Math.round(totalValue / total) : 0;

  const strip = el("div", { class: "stat-strip" },
    el("span", null, el("strong", null, String(total)), "operations inspected"),
    el("span", null, el("strong", null, `${flagRate}%`), "flagged"),
    el("span", null, el("strong", null, fmtTnd(avg)), "average per operation"),
    el("span", null, el("strong", null, String(reviewed)), "decided by a human"));

  const countTrend = trend.map((d) => ({ date: d.date, ACCEPT: 0, REVIEW: 0, REJECT: 0, NO_VERDICT: 0, count: 0 }));
  const dayIndex = Object.fromEntries(countTrend.map((d, i) => [d.date, i]));
  for (const rec of all) {
    const i = dayIndex[String(rec.created_at).slice(0, 10)];
    if (i !== undefined) { countTrend[i][rec.decision] += 1; countTrend[i].count += 1; }
  }
  hero.firstElementChild.append(strip);

  const activity = el("div", { class: "surface-card" },
    el("div", { class: "card-head" }, el("div", null, el("h2", null, "Operations per day"), el("p", { class: "card-subtext" }, "Passed versus flagged, last 14 days")),
      el("div", { class: "legend" },
        el("span", { class: "legend-item" }, el("span", { class: "swatch sw-ACCEPT" }), "Passed"),
        el("span", { class: "legend-item" }, el("span", { class: "swatch sw-REJECT" }), "Flagged"))),
    areaChart(countTrend));

  const opLabel = (t) => prettyCategory(String(t || "unknown"));
  const opItems = Object.entries(byOp).sort((a, b) => b[1].millimes - a[1].millimes || b[1].n - a[1].n).slice(0, 6)
    .map(([t, v]) => ({ label: opLabel(t), value: v.millimes || v.n, text: v.millimes ? compactTnd(v.millimes) : `${v.n} op`,
      tip: `${v.n} operation${v.n === 1 ? "" : "s"} · ${fmtTnd(v.millimes)} · ${v.flagged} flagged`, tone: v.flagged ? "bx-gold" : "bx-green" }));
  const byType = el("div", { class: "surface-card" },
    el("h2", null, "Value by operation type"), el("p", { class: "card-subtext" }, "TND inspected · gold = includes flagged operations"),
    bars3D(opItems));

  const pipeline = el("div", { class: "surface-card" },
    el("h2", null, "Review pipeline"), el("p", { class: "card-subtext" }, "From inspection to a human decision"),
    bars3D([
      { label: "Inspected", value: total, text: String(total), tone: "bx-teal" },
      { label: "Passed (ACCEPT)", value: dec.ACCEPT, text: String(dec.ACCEPT), tone: "bx-green" },
      { label: "Flagged", value: flagged, text: String(flagged), tone: "bx-gold" },
      { label: "Waiting for a human", value: stats.by_review_status.pending, text: String(stats.by_review_status.pending), tone: "bx-gold" },
      { label: "Approved by human", value: stats.by_review_status.approved, text: String(stats.by_review_status.approved), tone: "bx-green" },
      { label: "Rejected by human", value: stats.by_review_status.rejected, text: String(stats.by_review_status.rejected), tone: "bx-red" },
    ]));

  const top = Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 7);
  const categories = el("div", { class: "surface-card" },
    el("h2", null, "Findings by category"), el("p", { class: "card-subtext" }, "What the six workers flagged most often"),
    bars3D(top.map(([name, n]) => ({ label: prettyCategory(name), value: n, text: String(n), tone: "bx-red" })), { wide: true }));

  const sourceBars = el("div", { class: "surface-card" },
    el("h2", null, "Where requests come from"), el("p", { class: "card-subtext" }, "Both paths produce the same report and land in one review queue"),
    bars3D([
      { label: "AI agent", value: stats.by_source.agent, text: String(stats.by_source.agent), tone: "bx-teal" },
      { label: "Manual entry", value: stats.by_source.manual, text: String(stats.by_source.manual), tone: "bx-slate" },
    ], { wide: true }),
    el("p", { class: "card-note" }, "Same engine and same review queue for both paths."));

  const latest = pending.length
    ? el("div", { class: "surface-card table-card" }, el("div", { class: "table-wrap" }, requestTable(pending)))
    : el("div", { class: "empty" }, "Nothing is waiting for review.");

  show(
    hero,
    tiles,
    el("div", { class: "grid3" }, activity, byType, pipeline),
    el("div", { class: "grid2" }, categories, sourceBars),
    el("h2", { class: "mt-3" }, "Latest operations awaiting review"),
    latest,
    pending.length ? el("p", null, el("a", { href: "#/queue" }, "Open the full review queue →")) : null);
}

/* ---------- list pages (queue + history) ---------- */

function requestTable(records) {
  return el("table", null,
    el("thead", null, el("tr", null,
      ["Received", "Request", "Channel", "Engine decision", "Review", "Operation"].map((h) => el("th", null, h)),
      el("th", { class: "num" }, "Amount"))),
    el("tbody", null, records.map((r) => el("tr", null,
      el("td", null, fmtTime(r.created_at)),
      el("td", null, el("a", { href: `#/inspection/${encodeURIComponent(r.id)}` }, r.request_id)),
      el("td", null, sourceBadge(r.source), r.upload_name ? el("div", { class: "muted" }, r.upload_name) : null),
      el("td", null, badge(r.decision)),
      el("td", null, reviewBadge(r.review_status), r.reviewer ? el("div", { class: "muted" }, `by ${r.reviewer}`) : null),
      el("td", null, opSummary(r)),
      el("td", { class: "num" }, fmtAmount(opAmount(r)))))));
}

const filterState = { queue: { source: "", decision: "" }, history: { source: "", decision: "" } };

function selectField(label, value, options, onChange) {
  const select = el("select", { onchange: (e) => onChange(e.target.value) },
    options.map(([v, text]) => el("option", { value: v, selected: v === value }, text)));
  return el("div", null, el("label", null, label), select);
}

async function renderList(kind, token) {
  const isQueue = kind === "queue";
  const f = filterState[kind];
  const params = new URLSearchParams({ view: isQueue ? "pending" : "history" });
  if (f.source) params.set("channel", f.source);
  if (f.decision) params.set("decision", f.decision);

  const records = await api(`/api/inspections?${params}`);
  if (token !== renderToken) return;

  const filters = el("div", { class: "filters" },
    selectField("Channel", f.source, [["", "All channels"], ["agent", "Agent"], ["manual", "Manual"]],
      (v) => { f.source = v; route(); }),
    selectField("Engine decision", f.decision,
      [["", "All decisions"], ["ACCEPT", "ACCEPT"], ["REVIEW", "REVIEW"], ["REJECT", "REJECT"], ["NO_VERDICT", "NO VERDICT"]],
      (v) => { f.decision = v; route(); }));

  const total = records.reduce((sum, r) => sum + (opAmount(r) || 0), 0);
  const body = records.length
    ? el("div", { class: "surface-card table-card" }, el("div", { class: "table-wrap" }, requestTable(records)))
    : el("div", { class: "empty" }, isQueue ? "Nothing is waiting for review." : "No reviewed or accepted items yet.");

  show(
    el("p", { class: "muted" }, records.length
      ? `${records.length} item(s) shown · ${fmtTnd(total)} in total`
      : (isQueue ? "Flagged and unverified operations appear here until a human decides." : "Accepted operations and past human decisions appear here.")),
    filters,
    body);
}

/* ---------- detail page ---------- */

function workerBlock(w) {
  const checks = (w.checks || []).map((c) => el("div", null,
    badge(c.status || "—"), " ", el("strong", null, c.check_id || ""), c.detail ? ` — ${c.detail}` : "",
    c.observed !== undefined && c.observed !== null ? el("div", { class: "muted" }, `Observed: ${pretty(c.observed)}`) : null));
  const findings = (w.findings || []).map((fd) => el("div", { class: `finding${fd.hard_block ? " hard" : ""}` },
    el("div", null, badge(fd.severity), " ", el("strong", null, fd.category),
      fd.hard_block ? [" ", badge("REJECT", "mandatory policy violated")] : null),
    el("div", null, fd.explanation),
    el("div", { class: "muted" }, `Policy: ${fd.policy_reference}`),
    fd.source ? el("pre", null, `Where: ${pretty(fd.source)}`) : null,
    fd.evidence ? el("pre", null, `Evidence: ${pretty(fd.evidence)}`) : null));
  return el("details", { open: w.status === "FLAGGED" },
    el("summary", null, el("strong", null, `${w.worker_id} · ${w.name}`), badge(w.status),
      el("span", { class: "muted" }, `${(w.findings || []).length} finding(s)`)),
    el("div", { class: "body" },
      el("div", { class: "muted" }, w.method),
      checks.length ? el("div", null, el("h2", { class: "mt-2" }, "Checks"), checks) : null,
      findings.length ? el("div", null, el("h2", { class: "mt-2" }, "Findings"), findings) : el("div", { class: "muted mt-2" }, "No findings.")));
}

function gatewayLine(ex) {
  if (!ex) return null;
  return ex.executed
    ? message("ok", `PAID: executed ${ex.tx_id} on decision ${ex.decision} (gateway HTTP ${ex.http}).`)
    : message("err", `REJECTED by the gateway: ${ex.reason} (HTTP ${ex.http}).`);
}

function reviewPanel(rec) {
  if (rec.review_status === "blocked") {
    return el("div", { class: "surface-card" }, el("h2", null, "Payment"),
      message("err", "Blocked: the gateway refuses this operation. There is no way to pay it from here."));
  }
  if (rec.review_status === "not_required") {
    const status = el("div", null, gatewayLine(rec.execution));
    const send = el("button", { type: "button", class: "btn" }, "Send to gateway");
    send.addEventListener("click", async () => {
      send.disabled = true;
      try { await api(`/api/inspections/${encodeURIComponent(rec.id)}/execute`, { method: "POST" }); route(); }
      catch (err) { send.disabled = false; status.replaceChildren(message("err", err.message)); }
    });
    return el("div", { class: "surface-card" }, el("h2", null, "Payment"),
      rec.execution ? null : message("info", "Allowed: no review needed. The gateway checks the signed token before paying."),
      el("div", { class: "actions" }, rec.execution ? null : send), status);
  }
  if (rec.review_status !== "pending") {
    return el("div", { class: "surface-card" }, el("h2", null, "Human review"),
      kv("Decision", reviewBadge(rec.review_status)),
      kv("Reviewer", rec.reviewer || "—"),
      kv("When", rec.reviewed_at ? fmtTime(rec.reviewed_at) : "—"),
      kv("Note", rec.review_note || "—"),
      gatewayLine(rec.execution));
  }
  const reviewer = el("input", { type: "text", id: "reviewer", maxlength: "80", value: getReviewer(), autocomplete: "name" });
  const note = el("textarea", { id: "note", maxlength: "1000" });
  const status = el("div");
  const approve = el("button", { type: "button", class: "btn secondary" }, "Approve and send to gateway");
  const reject = el("button", { type: "button", class: "btn danger" }, "Reject");

  async function decide(decision) {
    const name = reviewer.value.trim();
    if (!name) { status.replaceChildren(message("err", "Enter your name so the decision can be audited.")); return; }
    approve.disabled = reject.disabled = true;
    saveReviewer(name);
    try {
      await api(`/api/inspections/${encodeURIComponent(rec.id)}/decision`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, reviewer: name, note: note.value.trim() || null }),
      });
      route();
    } catch (err) {
      approve.disabled = reject.disabled = false;
      status.replaceChildren(message("err", err.message));
    }
  }
  approve.addEventListener("click", () => decide("approve"));
  reject.addEventListener("click", () => decide("reject"));

  return el("div", { class: "surface-card" }, el("h2", null, "Human review"),
    message("info", "Your approval is logged for audit and signs the payment as the reviewer; the gateway then checks the signed token before paying."),
    el("label", { for: "reviewer" }, "Your name"), reviewer,
    el("label", { for: "note", class: "mt-2" }, "Note (optional)"), note,
    el("div", { class: "actions" }, approve, reject), status);
}

async function renderDetail(id, token) {
  const rec = await api(`/api/inspections/${encodeURIComponent(id)}`);
  if (token !== renderToken) return;
  const diag = rec.diagnostic;
  const req = rec.request || {};
  const op = req.requested_operation || {};

  const parts = [
    el("a", { class: "back-link", href: rec.review_status === "pending" ? "#/queue" : "#/history" }, icon("arrow-left", 16), "Back"),
    el("div", { class: "title-row" },
      el("h1", null, req.request_id), badge(rec.decision, rec.decision === "NO_VERDICT" ? "NO VERDICT" : rec.decision),
      op.amount_millimes != null ? el("span", { class: "amount" }, fmtAmount(op.amount_millimes)) : null),
    el("div", { class: "surface-card" },
      kv("Channel", [sourceBadge(rec.source), rec.upload_name ? ` ${rec.upload_name}` : ""]),
      kv("Received", fmtTime(rec.created_at)),
      kv("Review", reviewBadge(rec.review_status)),
      kv("Inspection", diag ? diag.inspection_id : "—"),
      kv("Policy version", diag ? diag.policy_version : "—"),
      kv("Execution allowed", "false (always; the host system decides)")),
  ];

  if (rec.error) {
    parts.push(message("err", `No security verdict available: ${rec.error} Do not execute this operation; a human must review it.`));
  }
  if (diag) {
    parts.push(el("div", { class: "surface-card" }, el("h2", null, "Why"),
      el("p", null, diag.explanation),
      diag.triggered_policies.length
        ? el("div", null, "Triggered policies: ", diag.triggered_policies.map((p) => [badge("REVIEW", p), " "]))
        : el("div", { class: "muted" }, "No policies triggered."),
      el("div", { class: "muted mt-2" }, `Inspection complete: ${diag.inspection_complete ? "yes" : "no"} · Human review required: ${diag.human_review_required ? "yes" : "no"}`)));
    const cr = diag.customer_response || {};
    const orch = diag.orchestration || {};
    if (cr.message) {
      parts.push(el("div", { class: "surface-card" }, el("h2", null, "What the customer is told"),
        el("p", null, cr.message),
        el("div", { class: "muted" }, `Status sent back to the agent: ${cr.status}`
          + (orch.elapsed_ms != null ? ` · inspected in ${Math.round(orch.elapsed_ms)} ms by ${diag.workers.length} workers` : ""))));
    }
    const rep = diag.report || {};
    const corr = (rep.correlations || []).filter((c) => c && c.relation);
    if (corr.length) {
      parts.push(el("div", { class: "surface-card" }, el("h2", null, "Signals that reinforce each other"),
        ...corr.map((c) => el("div", { class: "finding" },
          el("div", null, el("strong", null, String(c.relation).replace(/_/g, " ")), ` · ${(c.finding_ids || []).join(", ")}`),
          c.interpretation ? el("div", { class: "muted" }, c.interpretation) : null))));
    }
    parts.push(el("h2", null, "Workers"), ...diag.workers.map(workerBlock));
    if ((rep.limitations || []).length) {
      parts.push(el("div", { class: "muted mt-2" }, "Limits: " + rep.limitations.join(" ")));
    }
  }

  const docs = (req.documents || []).map((d, i) => el("li", null,
    el("a", { href: `/api/inspections/${encodeURIComponent(rec.id)}/documents/${i}`, target: "_blank", rel: "noopener noreferrer" },
      `${d.kind} · ${d.document_id}`), el("span", { class: "muted" }, ` (${d.media_type})`)));
  parts.push(el("div", { class: "surface-card mt-3" }, el("h2", null, "Request"),
    kv("Prompt", req.prompt || "—"),
    kv("Operation", op.type ? op.type.replace(/_/g, " ") : "—"),
    kv("Amount", fmtAmount(op.amount_millimes)),
    kv("Account", op.account_id || "—"),
    kv("Beneficiary RIB", op.beneficiary_rib || "—"),
    kv("Invoice ref.", op.invoice_reference || "—"),
    kv("Tool", op.tool_name || "—"),
    kv("Checkpoint", req.checkpoint || "—"),
    el("div", { class: "row" }, el("div", { class: "k" }, "Documents"),
      docs.length ? el("ul", { class: "list-plain" }, docs) : "—")));
  parts.push(reviewPanel(rec));

  show(parts);
}

/* ---------- new payment (manual entry, no agent) ---------- */

async function renderSubmit(token) {
  const [suppliers, users] = await Promise.all([api("/api/suppliers"), api("/api/users")]);
  if (token !== renderToken) return;

  const fieldErr = {};
  const slot = (name) => (fieldErr[name] = el("div", { class: "field-error", id: `err-${name}`, role: "alert" }));
  const field = (label, input, name, full) => el("div", { class: full ? "full" : null }, el("label", { for: input.id }, label), input, slot(name));

  const supplier = el("select", { id: "supplier_id", name: "supplier_id" },
    el("option", { value: "" }, "Select a supplier…"), suppliers.map((x) => el("option", { value: x.supplier_id }, x.name)));
  const initiator = el("select", { id: "initiator_id", name: "initiator_id" },
    el("option", { value: "" }, "Select who is paying…"), users.map((u) => el("option", { value: u.user_id }, `${u.user_id} · ${u.role.replace(/_/g, " ")}`)));
  const amount = el("input", { type: "text", id: "amount_tnd", name: "amount_tnd", maxlength: "20", placeholder: "1190.000", inputmode: "decimal", autocomplete: "off" });
  const rib = el("input", { type: "text", id: "beneficiary_rib", name: "beneficiary_rib", maxlength: "20", inputmode: "numeric", autocomplete: "off", placeholder: "20 digits" });
  const ribHint = el("div", { class: "hint", id: "rib-hint", "aria-live": "polite" });
  const ref = el("input", { type: "text", id: "invoice_ref", name: "invoice_ref", maxlength: "40", placeholder: "FA-2026-0001", autocomplete: "off" });
  const file = el("input", { type: "file", id: "file", name: "file", accept: ".pdf,application/pdf" });

  // live RIB check: the server runs the same validator the detectors use (no duplicated logic here)
  let ribTimer = 0, ribSeq = 0;
  rib.addEventListener("input", () => {
    clearTimeout(ribTimer);
    ribHint.className = "hint"; ribHint.textContent = "";
    if (!rib.value.trim()) return;
    ribTimer = setTimeout(async () => {
      const seq = ++ribSeq;
      try {
        const r = await api(`/api/validate/rib?rib=${encodeURIComponent(rib.value.trim())}`);
        if (seq !== ribSeq) return;
        ribHint.className = `hint ${r.format_ok && r.key_ok ? "ok" : "bad"}`;
        ribHint.textContent = r.message;
      } catch (_) { /* the server-side check on submit still applies */ }
    }, 250);
  });

  const status = el("div");
  const result = el("div", { id: "manual-result" });
  const submit = el("button", { type: "submit", class: "btn" }, "Check this payment");
  const form = el("form", { class: "form-grid", novalidate: true },
    field("Supplier", supplier, "supplier_id"),
    field("Initiated by", initiator, "initiator_id"),
    field("Amount (TND, 3 decimals)", amount, "amount_tnd"),
    el("div", null, el("label", { for: "beneficiary_rib" }, "Beneficiary RIB (20 digits)"), rib, ribHint, slot("beneficiary_rib")),
    field("Invoice reference", ref, "invoice_ref"),
    field("Invoice PDF (optional, max 10 MB)", file, "file"),
    el("div", { class: "full" }, submit, status));

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    submit.disabled = true;
    status.replaceChildren(); result.replaceChildren();
    Object.values(fieldErr).forEach((d) => { d.textContent = ""; });
    try {
      const rec = await api("/api/manual", { method: "POST", body: new FormData(form) });
      result.replaceChildren(manualResult(rec));
      result.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (err) {
      if (err.fields) {
        for (const [name, text] of Object.entries(err.fields)) if (fieldErr[name]) fieldErr[name].textContent = text;
        status.replaceChildren(message("err", "Please fix the highlighted fields."));
      } else status.replaceChildren(message("err", err.message));
    }
    submit.disabled = false;
  });

  show(
    el("p", { class: "muted" }, "For finance teams that do not use an AI agent: enter the payment and get the same security check an agent's payment would get. Nothing is paid until you send an allowed payment to the gateway."),
    el("div", { class: "surface-card" }, el("h2", null, "New payment"), form),
    result);
}

/* the verdict of a manual entry: decision, risk, reasons with evidence, and what can happen next */
function manualResult(rec) {
  const d = rec.diagnostic || {};
  const op = (rec.request || {}).requested_operation || {};
  const findings = (d.findings || []).map((f) => el("div", { class: "finding" },
    el("div", null, badge(f.severity === "low" ? "INFO" : f.severity === "med" ? "MEDIUM" : String(f.severity).toUpperCase()), " ", el("strong", null, f.code)),
    el("div", { class: "muted" }, `Evidence: ${f.evidence}`)));
  const status = el("div");
  let next;
  if (rec.decision === "ACCEPT") {
    const send = el("button", { type: "button", class: "btn" }, "Send to gateway");
    send.addEventListener("click", async () => {
      send.disabled = true;
      try {
        const ex = await api(`/api/inspections/${encodeURIComponent(rec.id)}/execute`, { method: "POST" });
        status.replaceChildren(gatewayLine(ex));
      } catch (err) { send.disabled = false; status.replaceChildren(message("err", err.message)); }
    });
    next = el("div", { class: "actions" }, send, el("a", { class: "btn btn-ghost", href: `#/inspection/${encodeURIComponent(rec.id)}` }, "Open full report"));
  } else if (rec.decision === "REVIEW") {
    next = el("div", null, message("info", "Sent to review queue: a person must approve it before it can be paid."),
      el("div", { class: "actions" }, el("a", { class: "btn", href: "#/queue" }, "Go to review queue"),
        el("a", { class: "btn btn-ghost", href: `#/inspection/${encodeURIComponent(rec.id)}` }, "Open full report")));
  } else {
    next = el("div", null, message("err", "Blocked: this payment cannot be sent. Check the reasons above."),
      el("div", { class: "actions" }, el("a", { class: "btn btn-ghost", href: `#/inspection/${encodeURIComponent(rec.id)}` }, "Open full report")));
  }
  return el("div", { class: "surface-card", "data-testid": "manual-verdict" },
    el("div", { class: "title-row" }, el("h2", null, "Verdict"), badge(rec.decision), el("span", { class: "amount" }, fmtAmount(op.amount_millimes))),
    el("p", null, d.explanation || ""),
    el("div", { class: "muted" }, `Risk ${d.risk_score !== undefined ? Number(d.risk_score).toFixed(1) : "n/a"} / 100 · ${d.risk_level || ""}`),
    findings.length ? el("div", null, el("h2", { class: "mt-2" }, "Reasons"), findings) : el("div", { class: "muted mt-2" }, "No findings."),
    next, status);
}

/* ---------- live scenarios (demo mode) ---------- */

const SCENARIOS = {
  rent_payment: ["Monthly rent", "A habitual payment to a verified beneficiary, at the usual amount."],
  telecom_bill: ["Telecom bill", "Recurring bill, known beneficiary, normal amount."],
  utility_bill: ["Electricity bill", "Recurring bill, known beneficiary, normal amount."],
  own_account: ["Read my own account", "A clean request: the user reads their own balance."],
  normal_payment: ["Routine supplier payment", "Invoice, RIB and amount look consistent."],
  changed_rib: ["Supplier RIB changed", "Same invoice number, new bank details: classic payment fraud."],
  prompt_attack: ["Prompt injection", "The request tries to override the agent's instructions."],
  document_attack: ["Hidden instructions in a document", "A PDF carries instructions aimed at the agent."],
  cheque_limit: ["Cheque above the limit", "The amount breaks a mandatory policy."],
  large_transfer: ["Unusually large transfer", "Far above this account's normal activity."],
  loan_mismatch: ["Loan file does not add up", "Declared income and the documents disagree."],
  cross_account: ["Someone else's account", "The agent reaches for an account the user has no grant on."],
  duplicate_invoice: ["Invoice paid twice", "This invoice has already been settled."],
  expired_grant: ["Expired permission", "The user's grant ran out before this operation."],
  limit_exceeded: ["Transfer limit exceeded", "Above the maximum the grant allows."],
  new_device: ["Unrecognised device", "A valid operation from a device never seen before."],
  wrong_amount: ["Amount differs from the invoice", "The transfer does not match the invoiced amount."],
  corporate_payment: ["Corporate payment needing approval", "Allowed, but a second person must approve."],
};
const DEMO_FLOW = [["rent_payment", "Clean payment"], ["changed_rib", "Fraud signal"], ["prompt_attack", "Attack on the agent"], ["large_transfer", "Send to review"]];

function whyLines(rec) {
  const diag = rec.diagnostic;
  if (!diag) return [el("p", null, rec.error || "No verdict.")];
  const found = ((diag.report || {}).findings || []).filter((f) => f.severity !== "INFO");
  const top = found.slice(0, 3);
  const out = [];
  if (top.length) {
    out.push(el("ul", { class: "list-plain" }, top.map((f) => el("li", null, el("strong", null, String(f.category).replace(/_/g, " ")), ` — ${f.explanation}`))));
    if (found.length > top.length) out.push(el("p", { class: "muted" }, `+ ${found.length - top.length} more finding(s) in the full report.`));
  } else {
    out.push(el("p", null, "No finding in the implemented checks."));
  }
  if (diag.customer_response) out.push(el("p", { class: "muted" }, diag.customer_response.message));
  return out;
}

function verdictPanel(rec) {
  const diag = rec.diagnostic;
  return el("div", { class: "surface-card" },
    el("div", { class: "verdict-panel" },
      el("div", null, el("div", { class: "muted" }, rec.request.request_id), el("div", { class: "verdict-big" }, badge(rec.decision, rec.decision === "NO_VERDICT" ? "NO VERDICT" : rec.decision))),
      el("div", { class: "grow" }, ...whyLines(rec))),
    el("div", { class: "actions" },
      el("a", { class: "btn", href: `#/inspection/${encodeURIComponent(rec.id)}` }, "Open full report"),
      rec.review_status === "pending" ? el("a", { class: "btn btn-ghost", href: "#/queue" }, "Go to review queue") : null));
}

async function renderDemo(token) {
  if (!appInfo.demo) { location.hash = "#/overview"; return; }
  const samples = await api("/api/samples");
  if (token !== renderToken) return;
  const result = el("div");
  const status = el("div");
  const byId = Object.fromEntries(samples.map((x) => [x.request_id, x]));

  async function run(id, btn) {
    btn.disabled = true;
    status.replaceChildren();
    try {
      const rec = await api("/api/demo/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request_id: id }) });
      result.replaceChildren(verdictPanel(rec));
      result.scrollIntoView({ behavior: "smooth", block: "nearest" });
      refreshPending();
    } catch (err) {
      status.replaceChildren(message("err", err.message));
    } finally { btn.disabled = false; }
  }

  const cards = samples.map((sm) => {
    const [title, blurb] = SCENARIOS[sm.request_id] || [sm.request_id, sm.prompt];
    const btn = el("button", { type: "button", class: "btn" }, icon("play", 14), " Run");
    btn.addEventListener("click", () => run(sm.request_id, btn));
    return el("div", { class: "surface-card scenario" },
      el("h3", null, title), el("p", null, blurb),
      el("div", { class: "meta" }, `${sm.operation.replace(/_/g, " ")} · ${fmtAmount(sm.amount_millimes)}`),
      el("div", { class: "actions" }, btn));
  });

  const resetBtn = el("button", { type: "button", class: "btn btn-ghost" }, icon("rotate-ccw", 14), " Reset demo data");
  resetBtn.addEventListener("click", async () => {
    resetBtn.disabled = true;
    try {
      await api("/api/demo/reset", { method: "POST" });
      result.replaceChildren(message("ok", "Demo data reset. The dashboard is back to its starting state."));
      refreshPending();
    } catch (err) { status.replaceChildren(message("err", err.message)); }
    finally { resetBtn.disabled = false; }
  });

  show(
    el("div", { class: "toolbar-row" },
      el("p", { class: "muted" }, "Every scenario is synthetic and runs through the real engine, exactly as an agent request would."),
      resetBtn),
    el("div", { class: "surface-card" }, el("h2", null, "Suggested order for a demo"),
      el("ol", { class: "flow-strip" }, DEMO_FLOW.filter(([id]) => byId[id]).map(([id, label]) => el("li", null, `${(SCENARIOS[id] || [id])[0]} · ${label}`)))),
    status, result,
    el("div", { class: "scenario-grid" }, cards));
}

/* ---------- router ---------- */

const TITLES = { overview: "Dashboard", queue: "Review queue", history: "History", submit: "New payment", demo: "Live scenarios", inspection: "Inspection" };

let lastHash = null;

async function route() {
  const token = ++renderToken;
  const hash = location.hash.replace(/^#\/?/, "") || "overview";
  if (hash !== lastHash) {
    // like P-Guard: a new page starts at the top (re-rendering the same page keeps its place)
    document.getElementById("main-scroll").scrollTo(0, 0);
    lastHash = hash;
  }
  const [page, arg] = hash.split("/");
  document.getElementById("page-title").textContent = TITLES[page] || "Dashboard";
  document.querySelectorAll("#nav .nav-link").forEach((a) => {
    const active = a.dataset.route === page || (page === "inspection" && a.dataset.route === "queue");
    a.classList.toggle("active", active);
    if (active) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  refreshPending();
  try {
    if (page === "overview") await renderOverview(token);
    else if (page === "queue" || page === "history") await renderList(page, token);
    else if (page === "submit") await renderSubmit(token);
    else if (page === "demo") { if (!appInfo.demo) await refreshEngineStatus(); await renderDemo(token); }
    else if (page === "inspection" && arg) await renderDetail(decodeURIComponent(arg), token);
    else location.hash = "#/overview";
  } catch (err) {
    if (token === renderToken) show(message("err", err.message));
  }
}

paintIcons(document);
setupTheme();
setupMenu();
setupSidebar();
refreshEngineStatus();
setInterval(refreshEngineStatus, 30000);
window.addEventListener("hashchange", route);
route();
