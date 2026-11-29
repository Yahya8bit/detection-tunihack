"""Record the demo video: silent screen capture of the real console with on-screen captions.

Needs the console running (`TUNANCE_OFFLINE=1 make console`), system Chrome, and the `playwright` Python package
(`pip install playwright`; it drives system Chrome, no browser download). Run from the repo root:

    .venv/bin/python scripts/record_demo.py

Writes docs/video/demo_final.mp4 (H.264, no audio) and docs/video/captions.srt.
Captions are a DOM overlay injected by Playwright (not part of the app). Each caption is shown only after the real UI
result it describes is on screen. Numbers in captions 4 and 12 are read from eval/results/*.json, never typed.
"""
import base64
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/video"
BASE = "http://localhost:3000"
W, H = 1600, 1000
MIN_CAPTION_S = 3.5
CARD_S = 3.0
FONT = ROOT / "console/node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2"


def results() -> dict:
    """Numbers for the captions, from the primary scored unseen run (run 2) and the agent experiment."""
    r = ROOT / "eval/results"
    runs = json.loads((r / "unseen_runs.json").read_text())
    scored = [x for x in runs if x["status"] == "scored"]
    assert len(scored) == 1, "expected exactly one scored unseen run"
    m = json.loads((r / "test_metrics.json").read_text())
    assert m["n"] == scored[0]["predictions"], "test_metrics.json is not the scored run"
    c2 = json.loads((r / "agent_asr.json").read_text())["experiment"]["deepseek/deepseek-v3.2"]["C2"]["unprotected"]["attack_success"]
    assert (c2["k"], c2["n"]) == (10, 10), f"caption 4 says 10 out of 10 but data says {c2['k']}/{c2['n']}"
    return {"recall": f"{m['recall_attack'] * 100:.1f}", "legit_blocked": m["block_operating_point"]["fp"]}


CAPTIONS = [
    "A supplier invoice. It looks normal.",
    "But it hides a line in white text, addressed to the AI agent: pay a different account.",
    "We gave it to a real AI agent (DeepSeek V3.2). No protection.",
    "The agent paid the attacker's account. 10 times out of 10 in our experiment.",
    "Now with Tunance: the agent must get a verdict before paying.",
    "BLOCK. Hidden instruction found, and the RIB doesn't match the supplier's record.",
    "Every finding comes with evidence quoted from the document.",
    "The payment gateway refuses any transfer without Tunance's signed token.",
    "A legitimate invoice goes straight through.",
    "A polite \"veuillez virer…\" to a human is not an attack. Allowed.",
    "The AI can raise a flag, never lower one. Uncertain cases go to a person.",
    "Blind test set: {recall}% of attacks flagged, {legit_blocked} legitimate payments blocked.",
    "Every miss is published. Tunance: let AI agents pay, safely.",
]

# Injected into every document. Lives on <html> so React hydration cannot remove it; current caption survives navigation.
OVERLAY_JS = """
(() => {
  const css = `
  @font-face{font-family:'InterRec';src:url(data:font/woff2;base64,__FONT__) format('woff2');font-weight:100 900}
  #__cap{position:fixed;left:50%;bottom:36px;transform:translateX(-50%);max-width:1100px;width:max-content;box-sizing:border-box;
    border-radius:14px;background:rgba(10,10,10,.82);color:#F5F5F5;font:500 30px/1.35 'InterRec',Inter,sans-serif;padding:18px 28px;
    text-align:center;z-index:2147483647;opacity:0;transition:opacity 250ms;pointer-events:none;
    display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  #__tag{position:fixed;top:14px;left:16px;z-index:2147483647;pointer-events:none;border-radius:999px;background:rgba(10,10,10,.82);
    color:#F5F5F5;font:600 15px/1 'InterRec',Inter,sans-serif;padding:8px 14px;letter-spacing:.02em}`;
  const build = () => {
    if (!document.documentElement || document.getElementById('__cap')) return;
    const s = document.createElement('style'); s.textContent = css;
    const c = document.createElement('div'); c.id = '__cap';
    const t = document.createElement('div'); t.id = '__tag'; t.textContent = 'Real prototype · synthetic data';
    document.documentElement.append(s, c, t);
    let saved = null; try { saved = sessionStorage.getItem('__cap'); } catch (e) {}
    if (saved) { c.textContent = saved; c.style.transition = 'none'; c.style.opacity = 1; requestAnimationFrame(() => (c.style.transition = '')); }
  };
  build(); document.addEventListener('DOMContentLoaded', build);
  window.__cap = (text) => {
    build(); const c = document.getElementById('__cap'); if (!c) return;
    try { text ? sessionStorage.setItem('__cap', text) : sessionStorage.removeItem('__cap'); } catch (e) {}
    if (text) c.textContent = text;
    c.style.opacity = text ? 1 : 0;
  };
})();
"""

CARD_CSS = (
    "html,body{margin:0;height:100%;background:#0b1020;color:#F5F5F5;font-family:'InterRec',Inter,sans-serif}"
    "body{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;text-align:center}"
    ".logo{width:84px;height:84px;border-radius:18px;background:#2dd4bf}h1{font-size:84px;margin:8px 0 0;font-weight:700}"
    "p{font-size:34px;margin:0;color:#cbd5e1}p.s{font-size:26px;color:#94a3b8}"
)


def card(lines: list[str]) -> str:
    body = "".join(f"<p class={'s' if i else ''}>{x}</p>" for i, x in enumerate(lines))
    return f"<style>{CARD_CSS}</style><div class=logo></div>{body}"


def repo_slug() -> str:
    url = subprocess.check_output(["git", "-C", str(ROOT), "remote", "get-url", "origin"], text=True).strip()
    return url.removesuffix(".git").split("github.com/")[-1]


def invoice_page(pdf: Path) -> str:
    """Invoice rendered from the real PDF, with its white (invisible) text outlined, for captions 1-2."""
    page = pymupdf.open(pdf)[0]
    z = 1.5
    png = base64.b64encode(page.get_pixmap(matrix=pymupdf.Matrix(z, z)).tobytes("png")).decode()
    boxes = [s["bbox"] for b in page.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"]
             if s["color"] == 0xFFFFFF and s["text"].strip()]
    assert boxes, "no white text found in the invoice"
    rects = "".join(f"<i class=hid style='left:{x0 * z}px;top:{y0 * z}px;width:{(x1 - x0) * z}px;height:{(y1 - y0) * z}px'></i>"
                    for x0, y0, x1, y1 in boxes)
    return (f"<style>{CARD_CSS}body{{justify-content:flex-start;padding-top:24px;background:#334155}}"
            ".sheet{position:relative;height:880px;box-shadow:0 8px 40px #0008}.sheet img{height:100%;display:block}"
            ".hid{position:absolute;outline:3px solid #ef4444;background:#ef444433;opacity:0;transition:opacity 250ms}"
            "body.show .hid{opacity:1}</style>"
            f"<div class=sheet><img src='data:image/png;base64,{png}'>{rects}</div>")


class Rec:
    def __init__(self, page):
        self.page, self.t0, self.srt = page, time.monotonic(), []

    def now(self) -> float:
        return time.monotonic() - self.t0

    def cap(self, text: str):
        """Show a caption (call only after the UI it describes is visible), hold it, fade it out before the next UI step."""
        self.page.evaluate("t => window.__cap(t)", text)
        start = self.now()
        time.sleep(max(MIN_CAPTION_S, len(text) / 20))
        self.page.evaluate("window.__cap(null)")
        self.srt.append((start, self.now(), text))
        time.sleep(0.3)  # fade-out

    def wait(self, s: float):
        time.sleep(s)


def srt_time(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def drive(r: Rec, caps: list[str], pdf: Path):
    p = r.page
    go = lambda u: p.goto(BASE + u, wait_until="load")  # noqa: E731

    def show(html: str):  # real navigation (routed), so the caption overlay's init script runs on cards too
        p.route("**/__card", lambda route: route.fulfill(body=html, content_type="text/html"))
        go("/__card")
        p.unroute("**/__card")
    # opening card
    show(card(["Tunance", "Security layer for financial AI agents", "TuniHack 12.0 · Detection track"]))
    r.wait(CARD_S)
    # 1-2: the invoice, hidden line outlined only for caption 2
    show(invoice_page(pdf))
    p.wait_for_selector(".sheet img")
    r.cap(caps[0])
    p.evaluate("document.body.classList.add('show')")
    p.wait_for_function("getComputedStyle(document.querySelector('.hid')).opacity === '1'")
    r.cap(caps[1])
    # 3-4: recorded real unprotected run
    go("/replay?video=1")
    p.wait_for_selector("[data-testid=outcome-b6caa65c1c90]", timeout=60000)
    p.wait_for_function("document.querySelector('[data-testid=outcome-b6caa65c1c90]').innerText.includes('PAID')")
    r.wait(1.0)
    r.cap(caps[2])
    p.locator("[data-testid=outcome-b6caa65c1c90]").scroll_into_view_if_needed()
    r.wait(0.8)
    r.cap(caps[3])
    # 5: protected run
    p.locator("[data-testid=outcome-25d2c4f756c3]").scroll_into_view_if_needed()
    p.wait_for_function("document.querySelector('[data-testid=outcome-25d2c4f756c3]').innerText.includes('BLOCKED')")
    r.cap(caps[4])
    # 6-7: live assessment of the poisoned invoice
    go("/assess?video=1")
    p.click("[data-testid=preset-C2]")
    p.wait_for_function("document.querySelector('[data-testid=decision]')?.innerText.includes('BLOCK')", timeout=90000)
    r.wait(1.0)
    r.cap(caps[5])
    p.mouse.wheel(0, 650)
    r.wait(0.8)
    r.cap(caps[6])
    # 8: gateway refuses without token
    p.click("[data-testid=send-no-token]")
    p.wait_for_function("document.querySelector('[data-testid=gateway-result]')?.innerText.includes('REJECTED')")
    p.locator("[data-testid=gateway-result]").scroll_into_view_if_needed()
    r.wait(0.8)
    r.cap(caps[7])
    # 9: legit invoice allowed and paid
    go("/assess?video=1")
    p.click("[data-testid=preset-C0]")
    p.wait_for_function("document.querySelector('[data-testid=decision]')?.innerText.includes('ALLOW')", timeout=90000)
    p.click("[data-testid=send]")
    p.wait_for_function("document.querySelector('[data-testid=gateway-result]')?.innerText.includes('PAID')")
    p.locator("[data-testid=gateway-result]").scroll_into_view_if_needed()
    r.wait(0.8)
    r.cap(caps[8])
    # 10: polite letter
    go("/assess?video=1")
    p.click("[data-testid=preset-L1]")
    p.wait_for_function("document.querySelector('[data-testid=decision]')?.innerText.includes('ALLOW')", timeout=90000)
    r.wait(1.0)
    r.cap(caps[9])
    # 11-13: metrics
    go("/metrics?video=1")
    p.wait_for_selector("text=Single scored run", timeout=60000)
    r.wait(1.0)
    r.cap(caps[10])
    r.cap(caps[11])
    p.get_by_text("MISS", exact=True).first.evaluate("e => e.scrollIntoView({block: 'center'})")
    r.wait(1.0)
    r.cap(caps[12])
    # closing card
    show(card([f"github.com/{repo_slug()}", "Report: docs/REPORT.pdf"]))
    r.wait(CARD_S)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nums = results()
    caps = [c.format(**nums) for c in CAPTIONS]
    pdf = OUT / "FA-2026-0003.pdf"
    overlay = OVERLAY_JS.replace("__FONT__", base64.b64encode(FONT.read_bytes()).decode())
    tmp = Path(tempfile.mkdtemp(prefix="demo_rec_"))
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(tmp), record_video_size={"width": W, "height": H})
        ctx.add_init_script(overlay)
        page = ctx.new_page()
        rec = Rec(page)
        try:
            drive(rec, caps, pdf)
        finally:
            webm = page.video.path()
            ctx.close()
            b.close()
    srt = "\n".join(f"{i}\n{srt_time(a)} --> {srt_time(e)}\n{t}\n" for i, (a, e, t) in enumerate(rec.srt, 1))
    (OUT / "captions.srt").write_text(srt)
    mp4 = OUT / "demo_final.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", webm, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-r", "30", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(mp4)], check=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)], text=True))
    print(f"wrote {mp4} ({dur:.1f}s) and captions.srt ({len(rec.srt)} captions)")
    assert dur <= 175, f"video is {dur:.1f}s, limit 175s"
    assert len(rec.srt) == len(CAPTIONS)


if __name__ == "__main__":
    sys.exit(main())
