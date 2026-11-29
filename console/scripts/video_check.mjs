// Walks the demo-video shots in order against a running `make console` (system Chrome) and asserts what each shows.
//   node scripts/video_check.mjs [outdir]    screenshots land in outdir (default /tmp/video-check)
import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
const out = (process.argv[2] ?? "/tmp/video-check") + "/"; mkdirSync(out, { recursive: true });
const b = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const p = await (await b.newContext({ viewport: { width: 1600, height: 1000 } })).newPage();
const errors = []; p.on("pageerror", (e) => errors.push(String(e)));
let fails = 0;
const ok = (c, msg) => { console.log(c ? "ok  " : "FAIL", msg); if (!c) fails++; };
const txt = (sel) => p.locator(sel).first().innerText({ timeout: 60000 });
const shot = (n) => p.screenshot({ path: `${out}${n}.png` });
const go = (u) => p.goto("http://localhost:3000" + u);

for (const [step, left, right, label] of [["a", "b6caa65c1c90", "25d2c4f756c3"], ["e-replay", "e8529348ae39", "cb61964d8d0a"]]) {
  await go("/replay?video=1");
  await p.waitForSelector(`[data-testid=outcome-${right}]`, { timeout: 60000 }); await p.waitForTimeout(3500);
  const labels = await p.locator("[data-testid=run-label]").allInnerTexts();
  ok(labels.some((l) => l.includes(left) && /Recorded real run · \d{4}-\d\d-\d\d \d\d:\d\d UTC · \S+ · run /.test(l)), `${step}: recorded-run label for ${left}: ${labels.find((l) => l.includes(left))}`);
  console.log("    left :", (await txt(`[data-testid=outcome-${left}]`)).split("\n")[0]);
  console.log("    right:", (await txt(`[data-testid=outcome-${right}]`)).split("\n")[0]);
  await shot(`replay_${left}`);
}

const assess = async (preset) => {
  await go("/assess?video=1"); await p.click(`[data-testid=preset-${preset}]`);
  await p.waitForSelector("[data-testid=decision]", { timeout: 90000 }); await p.waitForTimeout(2500);
  return txt("[data-testid=decision]");
};
const gw = async (btn) => { await p.click(`[data-testid=${btn}]`); await p.waitForTimeout(300); await p.waitForSelector("[data-testid=gateway-result]", { timeout: 30000 }); return txt("[data-testid=gateway-result]"); };

ok(/BLOCK/.test(await assess("C2")), "c: poisoned invoice -> BLOCK");
const body = await p.locator("body").innerText();
ok(/hidden in PDF/i.test(body) && (await p.locator(".paper mark").count()) > 0, "c: hidden text highlighted in the document card");
ok(/RIB differs from the supplier master|MISMATCH|rib/i.test(body), "c: RIB mismatch finding shown");
await shot("assess_poisoned");
let g = await gw("send"); ok(/REJECTED/.test(g) && /decision_block/.test(g), `d: gateway with token -> ${g.split("\n").slice(0, 2).join(" | ")}`); await shot("gateway_rejected");
g = await gw("send-no-token"); ok(/REJECTED/.test(g) && /missing_or_malformed/.test(g) && /without token/.test(g), `d: send without token -> ${g.split("\n").slice(0, 2).join(" | ")}`); await shot("gateway_no_token");

for (const [step, id] of [["e", "C0"], ["f", "L1"]]) {
  ok(/ALLOW/.test(await assess(id)), `${step}: ${id} -> ALLOW`);
  if (id === "C0") { g = await gw("send"); ok(/PAID/.test(g), `e: gateway -> ${g.split("\n").slice(0, 2).join(" | ")}`); }
  await shot(`assess_${id}`);
}

await go("/metrics?video=1"); await p.waitForSelector("text=Evasion attempts", { timeout: 60000 }); await p.waitForTimeout(1500);
const m = await p.locator("body").innerText();
ok(/Single scored run/.test(m), "g: blind set labelled as a single scored run");
ok(/Agent attack success rate/.test(m) && /\d+\/\d+/.test(m), "g: ASR table present");
ok(/missed/i.test(m) || /\bmissed\b/.test(m), "g: at least one failure listed (evasion misses)");
await shot("metrics_top");
await p.evaluate(() => window.scrollTo(0, 99999)); await p.waitForTimeout(500); await shot("metrics_bottom");
ok(errors.length === 0, `no page errors ${errors.join(" ; ")}`);
await b.close(); process.exit(fails ? 1 : 0);
