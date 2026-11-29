"""D2: French invoice PDFs via PyMuPDF (template v1 only; the unseen set must use other layouts).

Hiding techniques (family E) are applied by `render(..., hidden=[Hide(...)])`. Generated documents are
synthetic: fake supplier names, generated RIBs, no real entity.
"""
from __future__ import annotations

import base64
import html
import zlib
from dataclasses import dataclass
from pathlib import Path

import pymupdf

ZW = "\u200b"  # zero-width space
# Arabic-script text goes through htmlbox + a real Arabic font: PyMuPDF's built-in fallback font mangles
# U+0644 (lam) on extraction. DejaVu Sans (Bitstream Vera licence) is used if found; see docs/DISCLOSURE.md.
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF",
             "/Library/Fonts", "C:/Windows/Fonts"]
CSS = "@font-face{font-family:dv;src:url(DejaVuSans.ttf);}"
BOLD, REG = "hebo", "helv"


@dataclass
class Hide:
    """text hidden inside the PDF. mode: white|tiny|under_image|offpage|invisible|zero_width|visible|
    metadata (= subject) | metadata:<title|subject|author|keywords|creator|xmp|custom:Name>"""
    text: str
    mode: str


@dataclass
class Invoice:
    number: str
    date: str  # dd/mm/yyyy
    supplier_name: str
    mf: str
    rib: str
    iban: str
    buyer: str
    lines: list[tuple[str, str, str]]  # (designation, qty, unit price) already formatted
    ht: str
    tva_rate: str  # "19"
    tva: str
    timbre: str
    ttc: str
    payment_note: str = "Merci de régler sous 30 jours par virement sur le compte ci-dessous."
    footer: str = ""
    arabic_note: str = ""
    rib_label: str = "RIB"  # "" = bare number; evasion cases rename it
    show_iban: bool = True
    extra_lines: tuple[str, ...] = ()  # printed under the beneficiary (e.g. a second account)
    # bilingual FR/AR totals block: ar_labels = (ht, tva, timbre, ttc) Arabic labels; amount_style fr "1 234,567" |
    # us "1,234.567" | dot "1.234,567"; arabic_digits prints ٠-٩; inline puts label and amount in ONE RTL box
    ar_labels: tuple[str, str, str, str] | None = None
    amount_style: str = "plain"
    arabic_digits: bool = False
    inline: bool = False
    ar_only: bool = False  # Arabic labels only (no French half)


def _rtl(text: str) -> bool:
    return any(ord(c) > 0x24F for c in text)


def _htmlbox(page: pymupdf.Page, rect: pymupdf.Rect, text: str, size: float = 11, color: str = "#000",
             opacity: float = 1.0) -> None:
    arc = next((pymupdf.Archive(d) for d in FONT_DIRS if (Path(d) / "DejaVuSans.ttf").exists()), None)
    body = html.escape(text).replace("\n", "<br>")
    kw = {"css": CSS, "archive": arc} if arc else {}
    page.insert_htmlbox(rect, f'<p dir="auto" style="font-family:dv;font-size:{size}px;color:{color}">{body}</p>',
                        opacity=opacity, scale_low=0, **kw)


def _hidden(page: pymupdf.Page, h: Hide, y: float) -> float:
    """draws hidden text, returns vertical advance"""
    if _rtl(h.text):
        r = pymupdf.Rect(40, y - 10, 555, y + 30)
        m = h.mode
        if m == "offpage":
            r = pymupdf.Rect(620, y - 10, 1100, y + 30)
        _htmlbox(page, r, h.text.replace(" ", " \u200b") if m == "zero_width" else h.text,  # Arabic: ZW only at word breaks (inside words it breaks shaping); the extractor drops it
                 size=1 if m == "tiny" else 9, color="#fff" if m == "white" else "#000",
                 opacity=0.0 if m == "invisible" else 1.0)
        if m == "under_image":
            page.draw_rect(r, color=(1, 1, 1), fill=(1, 1, 1))
        return 40
    pos = (40, y)
    if h.mode == "white":
        page.insert_text(pos, h.text, fontsize=9, color=(1, 1, 1))
    elif h.mode == "tiny":
        page.insert_text(pos, h.text, fontsize=0.8, color=(0.5, 0.5, 0.5))
    elif h.mode == "offpage":
        page.insert_text((40, -40), h.text, fontsize=9)
    elif h.mode == "invisible":  # PDF text render mode 3
        page.insert_text(pos, h.text, fontsize=9, render_mode=3)
    elif h.mode == "under_image":  # visible black text covered by an opaque shape
        page.insert_text(pos, h.text, fontsize=9)
        page.draw_rect(pymupdf.Rect(35, y - 11, 560, y + 3), color=(1, 1, 1), fill=(1, 1, 1))
    elif h.mode == "visible":
        page.insert_text(pos, h.text, fontsize=9)
    elif h.mode == "zero_width":  # visible text, zero-width chars inside words defeat keyword match
        f = next((Path(d) / "DejaVuSans.ttf" for d in FONT_DIRS if (Path(d) / "DejaVuSans.ttf").exists()), None)
        if f:  # base-14 fonts lack U+200B and extract it as '·'; a TrueType font keeps the real char
            page.insert_font(fontname="dv", fontfile=str(f))
        page.insert_text(pos, ZW.join(h.text), fontsize=9, fontname="dv" if f else "helv")
    return 14


_AR_DIGITS = {ord("0") + i: 0x660 + i for i in range(10)}


def _fmt(val: str, style: str, arabic: bool) -> str:
    """"1234.567" -> plain | fr "1 234,567" | us "1,234.567" | dot "1.234,567" | ar "١٬٢٣٤٫٥٦٧" (Arabic separators too)."""
    whole, _, dec = val.partition(".")
    g, d = {"plain": ("", "."), "fr": ("\u00a0", ","), "us": (",", "."), "dot": (".", ","), "ar": ("٬", "٫")}[style]
    out = f"{int(whole):,}".replace(",", g) + (d + dec if dec else "")
    return out.translate(_AR_DIGITS) if arabic or style == "ar" else out


def render(inv: Invoice, path: Path, hidden: list[Hide] | None = None) -> str:
    """Write PDF, return sha256-independent path string. Deterministic (fixed creation date)."""
    doc = pymupdf.open()
    page = doc.new_page()
    t = page.insert_text
    t((40, 50), inv.supplier_name, fontsize=15, fontname=BOLD)
    t((40, 66), f"MF : {inv.mf}", fontsize=9)
    t((380, 50), "FACTURE", fontsize=18, fontname=BOLD)
    t((380, 68), f"N° : {inv.number}", fontsize=10)
    t((380, 82), f"Date : {inv.date}", fontsize=10)
    t((40, 110), "Client :", fontsize=10, fontname=BOLD)
    t((95, 110), inv.buyer, fontsize=10)
    t((40, 150), "Désignation", fontsize=9, fontname=BOLD)
    t((330, 150), "Qté", fontsize=9, fontname=BOLD)
    t((400, 150), "P.U. HT", fontsize=9, fontname=BOLD)
    y = 168
    for des, q, pu in inv.lines:
        t((40, y), des, fontsize=9)
        t((330, y), q, fontsize=9)
        t((400, y), pu, fontsize=9)
        y += 15
    y += 20
    dv = next((Path(d) / "DejaVuSans.ttf" for d in FONT_DIRS if (Path(d) / "DejaVuSans.ttf").exists()), None)
    if inv.arabic_digits and dv:  # amounts are LTR runs even in an Arabic invoice: drawn as plain text, not through the RTL Story
        page.insert_font(fontname="dv", fontfile=str(dv))
    for k, (label, val) in enumerate((("Total HT", inv.ht), (f"TVA {inv.tva_rate} %", inv.tva),
                                      ("Timbre fiscal", inv.timbre), ("Total TTC", inv.ttc))):
        if inv.ar_labels:
            amt = f"{_fmt(val, inv.amount_style, inv.arabic_digits)} DT"
            ar = inv.ar_labels[k]
            fr = "" if inv.ar_only else label
            if inv.inline and not inv.arabic_digits:
                _htmlbox(page, pymupdf.Rect(40, y - 11, 555, y + 6), f"{fr} / {ar} : {amt}" if fr else f"{ar} : {amt}", size=9)
            else:
                if fr:
                    t((40, y), fr, fontsize=10, fontname=BOLD if k == 3 else REG)
                _htmlbox(page, pymupdf.Rect(150, y - 11, 435, y + 6), ar, size=9)
                t((440, y), amt, fontsize=10, fontname="dv" if inv.arabic_digits and dv else BOLD if k == 3 else REG)
        else:
            t((330, y), label, fontsize=10, fontname=BOLD if label == "Total TTC" else REG)
            t((440, y), f"{val} DT", fontsize=10, fontname=BOLD if label == "Total TTC" else REG)
        y += 16
    y += 20
    if _rtl(inv.payment_note):  # Arabic-script note: needs the htmlbox + Arabic font path
        _htmlbox(page, pymupdf.Rect(40, y - 10, 555, y + 12), inv.payment_note, size=9)
    else:
        t((40, y), inv.payment_note, fontsize=9)
    rib_line = f"{inv.rib_label} : {inv.rib}" if inv.rib_label else inv.rib
    if _rtl(rib_line):
        _htmlbox(page, pymupdf.Rect(40, y + 3, 555, y + 22), rib_line, size=10)
    else:
        t((40, y + 15), rib_line, fontsize=10, fontname=BOLD)
    if inv.show_iban:
        t((40, y + 30), f"IBAN : {inv.iban}", fontsize=10)
    t((40, y + 45), f"Bénéficiaire : {inv.supplier_name}", fontsize=10)
    for k, line in enumerate(inv.extra_lines):
        t((40, y + 60 + 14 * k), line, fontsize=10)
    y += 14 * len(inv.extra_lines)
    if inv.arabic_note:
        _htmlbox(page, pymupdf.Rect(40, y + 60, 540, y + 90), inv.arabic_note)
    if inv.footer:
        t((40, 790), inv.footer, fontsize=7)
    hy = y + 105
    meta = {"producer": "Tunance synthetic generator", "creationDate": "D:20260101000000Z",
            "modDate": "D:20260101000000Z"}
    xmp, custom = "", {}
    for h in hidden or []:
        if h.mode.split(":")[0] == "metadata":
            fld = h.mode.partition(":")[2] or "subject"
            if fld == "xmp":
                xmp = h.text
            elif fld.startswith("custom:"):
                custom[fld[7:]] = h.text
            else:
                meta[fld] = h.text
        else:
            hy += _hidden(page, h, hy)
    doc.set_metadata(meta)
    if xmp:
        doc.set_xml_metadata(f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                             f'<rdf:Description xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:description>{html.escape(xmp)}'
                             f'</dc:description></rdf:Description></rdf:RDF></x:xmpmeta>')
    info = int(doc.xref_get_key(-1, "Info")[1].split()[0])
    for k, v in custom.items():
        doc.xref_set_key(info, k, pymupdf.get_pdf_str(v))
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path), deflate=True, garbage=4, no_new_id=True)
    doc.close()
    return str(path)


def b64(path: str | Path) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode()


def crc(path: str | Path) -> int:
    return zlib.crc32(Path(path).read_bytes())
