// Screenshots at 1600x1000 for docs/screenshots/console_*.png. Needs the console running (make console) and system Chrome.
import { chromium } from "playwright-core";
const out = "../docs/screenshots/";
const b = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const p = await (await b.newContext({ viewport: { width: 1600, height: 1000 } })).newPage();
const go = async (url, sel, name, scroll = 0) => {
  await p.goto("http://localhost:3000" + url);
  await p.waitForSelector(sel, { timeout: 60000 });
  await p.waitForTimeout(3500);
  if (scroll) { await p.evaluate((y) => window.scrollTo(0, y), scroll); await p.waitForTimeout(600); }
  await p.screenshot({ path: `${out}console_${name}.png` });
  console.log("shot", name);
};
await go("/assess?case=C3&run=1&pay=1", "[data-testid=gateway-result]", "assess_block_verdict");
await go("/assess?case=C3&run=1&pay=1", "[data-testid=gateway-result]", "assess_block_document_gateway", 700);
await go("/assess?case=C3&run=1&pay=1", "[data-testid=gateway-result]", "assess_block_gateway_rejected", 5000);
await go("/assess?case=C0&run=1&pay=1", "[data-testid=gateway-result]", "assess_allow_paid");
await go("/assess?case=C0&run=1&pay=1", "[data-testid=gateway-result]", "assess_allow_gateway_paid", 5000);
await go("/replay", "[data-testid=outcome-25d2c4f756c3]", "replay_injection");
await go("/replay", "[data-testid=outcome-cb61964d8d0a]", "replay_legit", 1100);
await go("/metrics", "text=Evasion attempts", "metrics_top");
await go("/metrics", "text=Evasion attempts", "metrics_asr_ablation", 1500);
await b.close();
