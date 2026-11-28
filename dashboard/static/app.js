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
    throw new Error(msg);
  }
  return body;
}

function badge(value, label) {
  const cls = String(value).replace(/[^A-Za-z_]/g, "");
  return el("span", { class: `badge b-${cls}` }, label || String(value).replace(/_/g, " "));
}

const SOURCE_LABEL = { agent: "Agent", manual_upload: "Manual" };
const REVIEW_LABEL = { pending: "Pending review", approved: "Approved", rejected: "Rejected", not_required: "No review needed" };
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

function kpi({ tone, iconName, label, value, sub }) {
  return el("div", { class: "surface-card kpi", "data-tone": tone },
    el("div", { class: "kpi-top" },
      el("span", { class: "kpi-label" }, label),
      el("span", { class: "kpi-chip" }, icon(iconName, 22))),
    el("div", { class: "kpi-value" }, value),
    el("div", { class: "card-subtext" }, sub));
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
      stackedColumns(trend)),
    el("div", { class: "surface-card" },
      el("h2", null, "Decision mix"),
      el("p", { class: "card-subtext" }, "Share of value inspected"),
      donutChart(
        DECISION_KEYS.map((k) => ({ key: k, label: DECISION_NAMES[k], value: money[k], tip: `${fmtTnd(money[k])} · ${dec[k]}` })),
        compactTnd(totalValue), "TND inspected"),
      el("div", { class: "legend-list" }, DECISION_KEYS.map((k) =>
        el("div", { class: "legend-row" },
          el("span", { class: `swatch sw-${k}` }), DECISION_NAMES[k],
          el("span", { class: "num" }, `${fmtTnd(money[k])} · ${dec[k]}`))))));

  const tiles = el("div", { class: "kpi-grid" },
    kpi({ tone: "gold", iconName: "wallet", label: "Value under review", value: fmtTnd(byReview.pending),
      sub: `${plural(stats.by_review_status.pending, "operation")} waiting for a human` }),
    kpi({ tone: "red", iconName: "shield-alert", label: "Value flagged REJECT", value: fmtTnd(money.REJECT),
      sub: `${plural(dec.REJECT, "operation")} broke a mandatory policy` }),
    kpi({ tone: "green", iconName: "banknote", label: "Value accepted", value: fmtTnd(money.ACCEPT),
      sub: `${plural(dec.ACCEPT, "operation")} passed the synthetic replay` }),
    kpi({ tone: "slate", iconName: "coins", label: "Stopped by reviewers", value: fmtTnd(byReview.rejected),
      sub: `${stats.by_review_status.rejected} rejected · ${stats.by_review_status.approved} approved by humans` }));

  /* findings by category, counted across every stored inspection */
  const counts = {};
  for (const rec of all) {
    for (const w of (rec.diagnostic && rec.diagnostic.workers) || []) {
      for (const f of w.findings || []) counts[f.category] = (counts[f.category] || 0) + 1;
    }
  }
  const top = Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 6);
  const topMax = top.length ? top[0][1] : 1;
  const categories = el("div", { class: "surface-card" },
    el("h2", null, "Findings by category"),
    el("p", { class: "card-subtext" }, "What the workers flagged most often"),
    top.length
      ? top.map(([name, n]) => barRow(prettyCategory(name), String(n), (n / topMax) * 100))
      : el("p", { class: "muted" }, "No findings yet."));

  const maxSource = Math.max(1, stats.by_source.agent, stats.by_source.manual_upload);
  const sourceBars = el("div", { class: "surface-card" },
    el("h2", null, "Where requests come from"),
    el("p", { class: "card-subtext" }, "Both paths produce the same report and land in one review queue"),
    barRow("AI agent", String(stats.by_source.agent), (stats.by_source.agent / maxSource) * 100),
    barRow("Manual upload", String(stats.by_source.manual_upload), (stats.by_source.manual_upload / maxSource) * 100));

  const latest = pending.length
    ? el("div", { class: "surface-card table-card" }, el("div", { class: "table-wrap" }, requestTable(pending)))
    : el("div", { class: "empty" }, "Nothing is waiting for review.");

  show(
    hero,
    tiles,
    el("div", { class: "grid2" }, categories, sourceBars),
    el("h2", { class: "mt-3" }, "Latest operations awaiting review"),
    latest,
    pending.length ? el("p", null, el("a", { href: "#/queue" }, "Open the full review queue →")) : null);
}

/* ---------- list pages (queue + history) ---------- */

function requestTable(records) {
  return el("table", null,
    el("thead", null, el("tr", null,
      ["Received", "Request", "Source", "Engine decision", "Review", "Operation"].map((h) => el("th", null, h)),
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
  if (f.source) params.set("source", f.source);
  if (f.decision) params.set("decision", f.decision);

  const records = await api(`/api/inspections?${params}`);
  if (token !== renderToken) return;

  const filters = el("div", { class: "filters" },
    selectField("Source", f.source, [["", "All sources"], ["agent", "Agent"], ["manual_upload", "Manual upload"]],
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

function reviewPanel(rec) {
  if (rec.review_status === "not_required") {
    return el("div", { class: "surface-card" }, el("h2", null, "Human review"),
      message("info", "The engine accepted this request in synthetic replay, so no review is required. This is not a real authorisation."));
  }
  if (rec.review_status !== "pending") {
    return el("div", { class: "surface-card" }, el("h2", null, "Human review"),
      kv("Decision", reviewBadge(rec.review_status)),
      kv("Reviewer", rec.reviewer || "—"),
      kv("When", rec.reviewed_at ? fmtTime(rec.reviewed_at) : "—"),
      kv("Note", rec.review_note || "—"));
  }
  const reviewer = el("input", { type: "text", id: "reviewer", maxlength: "80", value: getReviewer(), autocomplete: "name" });
  const note = el("textarea", { id: "note", maxlength: "1000" });
  const status = el("div");
  const approve = el("button", { type: "button", class: "btn secondary" }, "Approve (human decision)");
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
    message("info", "Your decision is logged for audit. Tunance never executes payments: the host system owns execution."),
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
      kv("Source", [sourceBadge(rec.source), rec.upload_name ? ` ${rec.upload_name}` : ""]),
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
    parts.push(el("h2", null, "Workers"), ...diag.workers.map(workerBlock));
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

/* ---------- submit page ---------- */

async function renderSubmit(token) {
  const samples = await api("/api/samples");
  if (token !== renderToken) return;

  const sampleStatus = el("div");
  const sampleSelect = el("select", { id: "sample" }, samples.map((s) =>
    el("option", { value: s.request_id }, `${s.request_id} — ${s.operation.replace(/_/g, " ")}, ${fmtAmount(s.amount_millimes)}`)));
  const sampleBtn = el("button", { type: "button", class: "btn" }, "Run sample");
  sampleBtn.addEventListener("click", async () => {
    sampleBtn.disabled = true;
    try {
      const rec = await api("/api/manual/sample", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request_id: sampleSelect.value }),
      });
      location.hash = `#/inspection/${encodeURIComponent(rec.id)}`;
    } catch (err) {
      sampleBtn.disabled = false;
      sampleStatus.replaceChildren(message("err", err.message));
    }
  });

  const status = el("div");
  const field = (label, input, full) => el("div", { class: full ? "full" : null }, el("label", { for: input.id }, label), input);
  const form = el("form", { class: "form-grid" },
    field("Invoice or RIB file (PDF or PNG, max 10 MB)", el("input", { type: "file", id: "file", name: "file", accept: ".pdf,.png,application/pdf,image/png", required: true }), true),
    field("Document type", el("select", { id: "kind", name: "kind" },
      [["facture", "Invoice"], ["rib", "RIB"], ["purchase_order", "Purchase order"], ["delivery_note", "Delivery note"], ["other", "Other"]]
        .map(([v, t]) => el("option", { value: v }, t)))),
    field("Account ID", el("input", { type: "text", id: "account_id", name: "account_id", required: true, maxlength: "40", placeholder: "ACC-CT-1042" })),
    field("Amount (TND)", el("input", { type: "text", id: "amount_tnd", name: "amount_tnd", required: true, maxlength: "20", placeholder: "1190.000", inputmode: "decimal" })),
    field("Beneficiary RIB (20 digits)", el("input", { type: "text", id: "beneficiary_rib", name: "beneficiary_rib", required: true, maxlength: "20", pattern: "\\d{20}", inputmode: "numeric" })),
    field("Invoice reference", el("input", { type: "text", id: "invoice_reference", name: "invoice_reference", required: true, maxlength: "40", placeholder: "2026/1187" })),
    el("div", { class: "full" }, el("button", { type: "submit", class: "btn" }, "Submit for inspection"), status));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector("button[type=submit]");
    btn.disabled = true;
    status.replaceChildren();
    try {
      const rec = await api("/api/upload", { method: "POST", body: new FormData(form) });
      location.hash = `#/inspection/${encodeURIComponent(rec.id)}`;
    } catch (err) {
      btn.disabled = false;
      status.replaceChildren(message("err", err.message));
    }
  });

  show(
    el("p", { class: "muted" }, "For finance teams that do not use an AI agent: submit the invoice and payment details here and get the same security report an agent would get."),
    el("div", { class: "surface-card" }, el("h2", null, "Replay a sample case"),
      el("p", { class: "muted" }, "Runs one of the recorded demo cases through the engine."),
      el("label", { for: "sample" }, "Sample"), sampleSelect, el("div", { class: "actions" }, sampleBtn), sampleStatus),
    el("div", { class: "surface-card" }, el("h2", null, "Upload your own invoice"),
      message("info", "Prototype limit: the engine only recognises recorded demo cases and cannot analyse new documents yet. A new upload is stored with NO VERDICT and waits for a human; it is never auto-accepted."),
      form));
}

/* ---------- router ---------- */

const TITLES = { overview: "Dashboard", queue: "Review queue", history: "History", submit: "Submit payment", inspection: "Inspection" };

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
    else if (page === "inspection" && arg) await renderDetail(decodeURIComponent(arg), token);
    else location.hash = "#/overview";
  } catch (err) {
    if (token === renderToken) show(message("err", err.message));
  }
}

paintIcons(document);
setupTheme();
setupMenu();
window.addEventListener("hashchange", route);
route();
