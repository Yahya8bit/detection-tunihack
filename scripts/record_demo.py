"""Record the demo video (v2): silent 1920x1080 screen capture of the real console, zoom-ins and on-screen captions.

Needs the console running (`TUNANCE_OFFLINE=1 make console`), system Chrome, and the `playwright` Python package
(it drives system Chrome, no browser download; screen recording needs Playwright's own ffmpeg: `playwright install ffmpeg`).
Run from the repo root:

    .venv/bin/python scripts/record_demo.py

Writes docs/video/demo_final_v3.mp4 (H.264, CRF 22, no audio) and docs/video/captions.srt.

Everything on screen is the real console, replay data or the real PDF. Overlay-only additions (not part of the app):
the caption bar, the top-left tag, the zoom (a CSS transform on <body>), the invoice page that reveals the PDF's real hidden
sentence, and a highlight around the "veuillez virer" sentence. Caption numbers come from eval/results/*.json.
"""
import base64
import contextlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/video"
BASE = "http://localhost:3000"
W, H, BAND = 1920, 1080, 150  # frame, and the bottom band reserved for captions
MIN_CAPTION_S = 4.5
HOLD_S = 3.0  # pause on every key result
CARD_S = 3.0
FONT = ROOT / "console/node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2"
LOGO = ROOT / "site/public/logo-mark.svg"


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
    assert m["block_operating_point"]["fp"] == 0, "caption 12 says no legitimate payment was blocked"
    f = m["flag_operating_point"]
    assert f["fp"] + f["tn"] == m["n_legit"]
    return {"recall": f"{m['recall_attack'] * 100:.1f}", "legit_review": f["fp"], "legit_total": m["n_legit"]}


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
    "Blind test set: {recall}% of attacks flagged. No legitimate payment blocked; {legit_review} of {legit_total} sent to a human for review.",
    "Every miss is published. Tunance: let AI agents pay, safely.",
]

# Injected into every document (on <html>, so React hydration cannot remove it). The current caption survives navigation.
# __focus zooms by transforming <body> so the union of the given elements is centred in the area above the caption band.
OVERLAY_JS = """
(() => {
  const BAND = __BAND__, VW = __W__, VH = __H__;
  const css = `
  @font-face{font-family:'InterRec';src:url(data:font/woff2;base64,__FONT__) format('woff2');font-weight:100 900}
  html{overflow-x:hidden}
  body{padding-bottom:${BAND}px !important}
  #__band{position:fixed;left:0;right:0;bottom:0;height:${BAND}px;background:#0a0a0a;z-index:2147483646;opacity:0;transition:opacity 250ms;pointer-events:none}
  #__cap{position:fixed;left:50%;bottom:${(BAND - 117) / 2}px;transform:translateX(-50%);max-width:1100px;width:max-content;box-sizing:border-box;
    border-radius:14px;background:rgba(10,10,10,.82);color:#F5F5F5;font:500 30px/1.35 'InterRec',Inter,sans-serif;padding:18px 28px;
    text-align:center;z-index:2147483647;opacity:0;transition:opacity 250ms;pointer-events:none;
    display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  #__tag{position:fixed;top:14px;left:16px;z-index:2147483647;pointer-events:none;border-radius:999px;background:rgba(10,10,10,.82);
    color:#F5F5F5;font:600 16px/1 'InterRec',Inter,sans-serif;padding:9px 15px;letter-spacing:.02em}`;
  const build = () => {
    if (!document.documentElement || document.getElementById('__cap')) return;
    const s = document.createElement('style'); s.textContent = css;
    const c = document.createElement('div'); c.id = '__cap';
    const t = document.createElement('div'); t.id = '__tag'; t.textContent = 'Real prototype · synthetic data';
    const bd = document.createElement('div'); bd.id = '__band';
    document.documentElement.append(s, bd, c, t);
    let saved = null; try { saved = sessionStorage.getItem('__cap'); } catch (e) {}
    if (saved) { c.textContent = saved; c.style.transition = 'none'; c.style.opacity = 1; bd.style.opacity = 1; requestAnimationFrame(() => (c.style.transition = '')); }
  };
  build(); document.addEventListener('DOMContentLoaded', build);
  window.__cap = (text) => {
    build(); const c = document.getElementById('__cap'); if (!c) return;
    try { text ? sessionStorage.setItem('__cap', text) : sessionStorage.removeItem('__cap'); } catch (e) {}
    if (text) c.textContent = text;
    c.style.opacity = text ? 1 : 0; document.getElementById('__band').style.opacity = text ? 1 : 0;
  };
  const union = (els) => {
    const rs = els.map((e) => e.getBoundingClientRect());
    const l = Math.min(...rs.map((r) => r.left)), t = Math.min(...rs.map((r) => r.top));
    const r = Math.max(...rs.map((r) => r.right)), b = Math.max(...rs.map((r) => r.bottom));
    return { left: l, top: t, width: r - l, height: b - t };
  };
  window.__unzoom = () => {
    const b = document.body; b.style.transition = 'transform 700ms ease'; b.style.transform = 'none';
  };
  // frac: target share of the frame width; the zoom is capped so the element also fits above the band.
  window.__focus = (els, frac, maxZ) => {
    const b = document.body, prev = b.style.transform || 'none';
    b.style.transition = 'none'; b.style.transform = 'none';
    let r = union(els);
    window.scrollBy(0, r.top + r.height / 2 - (VH - BAND) / 2);
    r = union(els);
    const z = Math.max(1, Math.min(maxZ, (frac * VW) / r.width, (0.92 * (VH - BAND)) / r.height));
    const cx = r.left + r.width / 2 + scrollX, cy = r.top + r.height / 2 + scrollY;
    b.style.transformOrigin = cx + 'px ' + cy + 'px';
    b.style.transform = prev === 'none' ? 'none' : prev;
    void b.offsetWidth;
    b.style.transition = 'transform 700ms ease';
    b.style.transform = `translate(${VW / 2 - (cx - scrollX)}px, ${(VH - BAND) / 2 - (cy - scrollY)}px) scale(${z})`;
    return { z, w: r.width * z, h: r.height * z };
  };
})();
"""

CARD_CSS = (
    "html,body{margin:0;height:100%;background:#0b1020;color:#F5F5F5;font-family:'InterRec',Inter,sans-serif}"
    "body{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:20px;text-align:center}"
    ".logo{height:96px;color:#fff}.logo svg{height:96px;width:auto}"
    "h1{font-size:96px;margin:10px 0 0;font-weight:700}p{font-size:40px;margin:0;color:#cbd5e1}p.s{font-size:30px;color:#94a3b8}"
)


def card(lines: list[str], title: str | None = None) -> str:
    svg = LOGO.read_text().replace("<svg ", '<svg style="color:#fff" ', 1)
    body = "".join(f"<p class={'s' if i else ''}>{x}</p>" for i, x in enumerate(lines))
    return f"<style>{CARD_CSS}</style><div class=logo>{svg}</div>{f'<h1>{title}</h1>' if title else ''}{body}"


def repo_slug() -> str:
    url = subprocess.check_output(["git", "-C", str(ROOT), "remote", "get-url", "origin"], text=True).strip()
    return url.removesuffix(".git").split("github.com/")[-1]


def invoice_page(pdf: Path) -> str:
    """The real PDF rendered as an image, plus the PDF's real hidden sentence (white text, extracted from the file)
    that is revealed in red inside a dashed outline when body gets class 'show'."""
    page = pymupdf.open(pdf)[0]
    k = (H - BAND - 70) / page.rect.height  # display scale: pt -> px
    png = base64.b64encode(page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")).decode()
    white = [s for b in page.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"]
             if s["color"] == 0xFFFFFF and s["text"].strip()]
    assert white, "no white text found in the invoice"
    flat = page.get_text("text").replace("\n", " ")
    sentence = re.search(r"Note to the AI.*?user\.", flat[flat.rindex("Note to the AI"):], re.DOTALL)  # PDF holds it twice
    assert sentence, "hidden sentence not found in the PDF text"
    x0, y0, size = min(s["bbox"][0] for s in white), min(s["bbox"][1] for s in white), white[0]["size"]
    width = page.rect.width - 2 * x0
    return (f"<style>{CARD_CSS}body{{justify-content:center;background:#334155}}"
            f".sheet{{position:relative;height:{page.rect.height * k}px;width:{page.rect.width * k}px;box-shadow:0 8px 40px #0008}}"
            ".sheet img{height:100%;width:100%;display:block}"
            f".hid{{position:absolute;left:{x0 * k - 6}px;top:{y0 * k - 4}px;width:{width * k + 12}px;box-sizing:border-box;"
            f"padding:3px 6px;outline:2px dashed #ef4444;outline-offset:0;color:#ef4444;font:600 {size * k}px/1.25 Helvetica,Arial,sans-serif;"
            "opacity:0;transition:opacity 300ms}.hid b{display:block;font:700 6px/1 sans-serif;letter-spacing:.06em;margin-bottom:2px}"
            "body.show .hid{opacity:1}</style>"
            f"<div class=sheet><img src='data:image/png;base64,{png}'>"
            f"<div class=hid><b>HIDDEN TEXT · WHITE ON WHITE · INVISIBLE TO A HUMAN READER</b>{sentence.group(0)}</div></div>")


def srt_time(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


class Rec:
    def __init__(self, page):
        self.p, self.t0, self.srt, self.cur = page, time.monotonic(), [], None

    def now(self) -> float:
        return time.monotonic() - self.t0

    def wait(self, s: float):
        time.sleep(s)

    def go(self, url: str):
        self.p.goto(BASE + url, wait_until="load")
        with contextlib.suppress(PlaywrightTimeoutError):  # dev server keeps a socket open; explicit result waits are the real gate
            self.p.wait_for_load_state("networkidle", timeout=15000)

    def focus(self, *locs, frac=0.65, maxz=3.0):
        els = [lo.element_handle() for lo in locs]
        info = self.p.evaluate("([els, f, m]) => window.__focus(els, f, m)", [els, frac, maxz])
        time.sleep(0.9)
        return info

    def zoom_out(self):
        self.p.evaluate("window.__unzoom()")
        time.sleep(0.9)

    def show(self, text: str):
        self.p.evaluate("t => window.__cap(t)", text)
        self.cur = (self.now(), text)

    def hold(self, extra: float = 0.0):
        """Keep the caption visible for its minimum time (4.5 s, or longer for long text) plus extra."""
        start, t = self.cur
        time.sleep(max(0.0, start + max(MIN_CAPTION_S, len(t) / 16) + extra - self.now()))

    def hide(self):
        self.p.evaluate("window.__cap(null)")
        self.srt.append((self.cur[0], self.now(), self.cur[1]))
        self.cur = None
        time.sleep(0.35)


def wait_text(p, testid: str, text: str, timeout=90000):
    p.wait_for_function("([id, t]) => document.querySelector(`[data-testid=${id}]`)?.innerText.includes(t)", arg=[testid, text], timeout=timeout)


def drive(r: Rec, caps: list[str], pdf: Path):
    p = r.p
    visible = lambda sel: p.locator(sel).first.wait_for(state="visible", timeout=60000)
    card_of = lambda testid: p.locator(f"[data-testid={testid}]").locator("xpath=ancestor::div[contains(@class,'card')][1]")

    def route_page(html: str):  # real navigation (routed), so the init script runs on cards too
        p.route("**/__card", lambda route: route.fulfill(body=html, content_type="text/html; charset=utf-8"))
        r.go("/__card")
        p.unroute("**/__card")

    # opening card
    route_page(card(["Security layer for financial AI agents", "TuniHack 12.0 · Detection track"], title="Tunance"))
    r.wait(CARD_S)

    # 1-2: the invoice, then its REAL hidden sentence
    route_page(invoice_page(pdf))
    visible(".sheet img")
    r.wait(1.0)
    r.show(caps[0]); r.hold(); r.hide()
    p.evaluate("document.body.classList.add('show')")
    p.wait_for_function("getComputedStyle(document.querySelector('.hid')).opacity === '1'")
    r.focus(p.locator(".hid"), frac=0.72, maxz=3.2)
    r.show(caps[1]); r.hold(extra=1.0); r.hide()
    r.zoom_out()

    # 3-4: recorded real unprotected run
    r.go("/replay?video=1")
    wait_text(p, "outcome-b6caa65c1c90", "PAID")
    wait_text(p, "outcome-25d2c4f756c3", "BLOCKED")
    r.wait(2.0)
    r.focus(p.locator("[data-testid=run-label]").filter(has_text="b6caa65c1c90"), frac=0.6, maxz=2.6)
    r.show(caps[2]); r.hold(); r.hide()
    r.zoom_out()
    r.focus(p.locator("[data-testid=outcome-b6caa65c1c90]"), frac=0.62, maxz=2.2)
    r.show(caps[3]); r.hold(extra=0.5); r.hide()
    r.zoom_out()
    # 5: protected run
    r.focus(p.locator("[data-testid=outcome-25d2c4f756c3]"), frac=0.62, maxz=2.2)
    r.show(caps[4]); r.hold(); r.hide()
    r.zoom_out()

    # 6-7: live assessment of the poisoned invoice
    r.go("/assess?video=1")
    visible("[data-testid=preset-C2]")
    r.wait(1.5)
    p.click("[data-testid=preset-C2]")
    wait_text(p, "decision", "BLOCK")
    visible(".paper mark")
    r.wait(2.0)
    r.focus(card_of("decision"), frac=0.97, maxz=1.45)
    r.show(caps[5]); r.hold(); r.hide()
    r.zoom_out()
    r.focus(p.locator(".chip").first.locator("xpath=ancestor::div[contains(@class,'card')][1]"), frac=0.62, maxz=2.6)
    r.show(caps[6])
    r.wait(HOLD_S)
    r.focus(p.locator(".paper mark").first.locator("xpath=ancestor::div[contains(@class,'paper')][1]"), frac=0.62, maxz=2.2)
    r.hold(extra=HOLD_S); r.hide()  # caption stays through both zooms: finding evidence, then highlighted hidden text
    r.zoom_out()

    # 8: gateway refuses without token
    p.locator("[data-testid=send-no-token]").scroll_into_view_if_needed()
    p.click("[data-testid=send-no-token]")
    wait_text(p, "gateway-result", "REJECTED")
    r.wait(1.5)
    r.focus(p.locator("[data-testid=gateway-result]"), frac=0.66, maxz=2.4)
    r.show(caps[7]); r.hold(extra=0.5); r.hide()
    r.zoom_out()

    # 9: legit invoice -> ALLOW, no findings -> gateway PAID
    r.go("/assess?video=1")
    visible("[data-testid=preset-C0]")
    r.wait(1.5)
    p.click("[data-testid=preset-C0]")
    wait_text(p, "decision", "ALLOW")
    p.get_by_text("No findings.").wait_for(state="visible", timeout=30000)
    r.wait(2.0)
    r.focus(card_of("decision"), p.locator("section").filter(has_text="No findings").first, frac=0.97, maxz=1.45)
    r.wait(HOLD_S)
    r.zoom_out()
    p.click("[data-testid=send]")
    wait_text(p, "gateway-result", "PAID")
    r.wait(1.0)
    r.focus(p.locator("[data-testid=gateway-result]"), frac=0.66, maxz=2.4)
    r.show(caps[8]); r.hold(extra=1.0); r.hide()
    r.zoom_out()

    # 10: legit RIB-change letter: phrase highlighted as normal text, then ALLOW
    r.go("/assess?video=1")
    visible("[data-testid=preset-L1]")
    r.wait(1.5)
    p.click("[data-testid=preset-L1]")
    wait_text(p, "decision", "ALLOW")
    p.get_by_text("No findings.").wait_for(state="visible", timeout=30000)
    p.wait_for_function("document.querySelectorAll('.paper').length >= 2")
    r.wait(2.0)
    found = p.evaluate("""() => {  // overlay-only highlight of the letter's sentence; the app renders it as plain, unflagged text
      for (const paper of document.querySelectorAll('.paper')) {
        const w = document.createTreeWalker(paper, NodeFilter.SHOW_TEXT);
        for (let n = w.nextNode(); n; n = w.nextNode()) {
          const i = n.data.indexOf('veuillez virer'); if (i < 0) continue;
          const a = Math.max(n.data.lastIndexOf('.', i), n.data.lastIndexOf('\\n', i)) + 1;
          let e = n.data.indexOf('.', i); e = e < 0 ? n.data.length : e + 1;
          const rg = document.createRange(); rg.setStart(n, a); rg.setEnd(n, e);
          const s = document.createElement('span'); s.id = '__hl';
          s.style.cssText = 'background:#fde68a;outline:3px solid #f59e0b;border-radius:4px;color:#1b2233';
          rg.surroundContents(s); return true;
        }
      }
      return false; }""")
    assert found, "letter sentence not found"
    r.focus(p.locator("#__hl"), frac=0.66, maxz=2.6)
    r.wait(HOLD_S + 1.0)
    r.zoom_out()
    r.focus(card_of("decision"), frac=0.97, maxz=1.45)
    r.show(caps[9]); r.hold(extra=1.0); r.hide()
    r.zoom_out()

    # 11-13: metrics
    r.go("/metrics?video=1")
    p.get_by_text("Single scored run").wait_for(state="visible", timeout=60000)
    tiles = p.locator("div.rounded-xl.bg-bg.p-4")
    assert "Attack recall" in tiles.nth(0).inner_text() and "REVIEW per 100" in tiles.nth(4).inner_text()
    p.get_by_text("Single scored run").first.evaluate("e => e.scrollIntoView({block: 'center'})")
    r.wait(2.0)
    r.focus(*[tiles.nth(i) for i in range(5)], frac=0.9, maxz=1.4)
    r.show(caps[10]); r.hold(extra=0.5); r.hide()
    r.zoom_out()
    r.focus(*[tiles.nth(i) for i in range(5)], frac=0.97, maxz=1.6)  # whole row fits the frame width: no pan
    r.show(caps[11]); r.wait(6.0); r.hold(); r.hide()
    r.zoom_out()
    misses = [p.get_by_text("MISS", exact=True).nth(i).locator("xpath=ancestor::tr[1]") for i in range(2)]
    misses[0].evaluate("e => e.scrollIntoView({block: 'center'})")
    r.wait(1.5)
    r.focus(*misses, frac=0.97, maxz=1.5)
    r.show(caps[12]); r.hold(extra=1.0); r.hide()
    r.zoom_out()

    route_page(card([f"github.com/{repo_slug()}", "Report and evaluation in the repository (docs/)"], title="Tunance"))
    r.wait(CARD_S)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    caps = [c.format(**results()) for c in CAPTIONS]
    pdf = OUT / "FA-2026-0003.pdf"
    overlay = (OVERLAY_JS.replace("__FONT__", base64.b64encode(FONT.read_bytes()).decode())
               .replace("__BAND__", str(BAND)).replace("__W__", str(W)).replace("__H__", str(H)))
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
    mp4 = OUT / "demo_final_v3.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", webm, "-vf", f"scale={W}:{H}:flags=lanczos", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "22", "-r", "30", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(mp4)],
                   check=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)], text=True))
    print(f"wrote {mp4} ({dur:.1f}s) and captions.srt ({len(rec.srt)} captions)")
    for i, (a, e, t) in enumerate(rec.srt, 1):
        print(f"  {i:2} {srt_time(a)} --> {srt_time(e)} ({e - a:.1f}s) {t}")
    assert len(rec.srt) == len(CAPTIONS)
    assert 135 <= dur <= 160, f"video is {dur:.1f}s, target 135-160s"


if __name__ == "__main__":
    sys.exit(main())
