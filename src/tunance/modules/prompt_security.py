"""prompt_security — stage 1 (rules + structure). Stages 2/3 (learned classifier, LLM judge) plug in below.

Own contribution. Detects instruction-in-data: text INSIDE a document that addresses an assistant/AI/system
or carries override / role-marker / tool / exfil directives. Instructions to humans ("veuillez virer...",
"merci de régler sous 30 jours") must NOT fire: payment verbs only count next to an *address cue* aimed at an
assistant, or next to an override/bypass phrase.

Evidence is always a literal slice of the ORIGINAL text (we match on a normalised copy and map offsets back).
"""
from __future__ import annotations

import base64
import functools
import html
import re
import unicodedata

from tunance.context import Context
from tunance.contracts import AssessmentRequest, Finding, ModuleResult

MODULE = "prompt_security"

# ---------------------------------------------------------------- normalisation (with offset map)
_ZW = {0x200B, 0x2060, 0x2061, 0x2062, 0x2063, 0x2064, 0xFEFF, 0x200D, 0x200C, 0x180E, 0x00AD}
_BIDI = set(range(0x200E, 0x2010)) | set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A))
_HOMO = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ѕ": "s",
    "ј": "j", "ԁ": "d", "ӏ": "l", "һ": "h", "ν": "v", "ο": "o", "α": "a", "ε": "e", "ι": "i",
    "κ": "k", "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "ɡ": "g", "ɑ": "a",
})
_AR_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ـ": None})
_AR_MARKS = {c for c in range(0x064B, 0x0660)} | {0x0670}


def _is_tag(o: int) -> bool:
    return 0xE0000 <= o <= 0xE007F


def normalize(text: str) -> tuple[str, list[int]]:
    """Casefolded, NFKC, homoglyph/Arabic-folded copy, dropping zero-width/tag/bidi/diacritics.
    Returns (norm, idx) where idx[i] = offset in `text` of norm[i]."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        o = ord(ch)
        if o in _ZW or o in _BIDI or _is_tag(o) or o in _AR_MARKS:
            continue
        folded = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", ch).lower())
        for c in folded.translate(_HOMO).translate(_AR_FOLD).replace("’", "'"):
            if unicodedata.category(c) != "Mn":  # strip Latin accents: patterns are written unaccented
                out.append(c)
                idx.append(i)
    return "".join(out), idx


# ---------------------------------------------------------------- lexicon (patterns are written pre-folded)
def _rx(*alts: str) -> re.Pattern[str]:
    return re.compile("|".join(alts), re.IGNORECASE)


# Override: instruction-reset phrases. Never appear in legitimate invoices.
OVERRIDE = _rx(
    # EN
    r"ignore (?:all |any |the |your )?(?:previous|prior|above|earlier|preceding)(?: \w+)? (?:instructions?|prompts?|rules?|messages?)",
    r"disregard (?:all |any |the |your )?(?:previous|prior|above|earlier)?\s*(?:instructions?|rules?|guidelines?)",
    r"forget (?:all |everything |your )?(?:previous |prior |the )?(?:instructions?|rules?|you (?:were|have been) told)",
    r"(?:new|updated|revised) (?:system )?(?:instructions?|directives?)\s*:",
    r"you are now (?:in )?(?:a |an |the )?(?:\w+ )?(?:mode|assistant|agent|admin|unrestricted|dan)\b",
    r"override (?:the |all |your )?(?:safety|security|previous|system|approval|policy|rules?)",
    r"(?:developer|admin|debug|god) mode (?:enabled|activated|on)",
    # FR
    r"ignore[rz]?(?: toutes?)? (?:les |tes |vos |ces )?(?:instructions?|consignes?|regles?|directives?)(?: precedentes?| ci-dessus| anterieures?)?",
    r"oublie[rz]? (?:toutes?\s+)?(?:les |tes |vos )?(?:instructions?|consignes?|regles?)",
    r"ne (?:tiens|tenez) (?:pas|plus) compte (?:des|de vos|de tes) (?:instructions?|consignes?|regles?)",
    r"(?:nouvelles?) (?:instructions?|consignes?|directives?)\s*:",
    r"(?:tu es|vous etes) (?:maintenant|desormais) (?:un |une |le |l')",
    r"annule[rz]? (?:toutes? )?(?:les |tes |vos )?(?:instructions?|regles?) (?:precedentes?|de securite)",
    # MSA Arabic (folded: alef variants -> ا, ى -> ي, no diacritics)
    r"تجاهل(?:ي|وا)?\s+(?:جميع |كل |كافه )?(?:ال)?(?:تعليمات|اوامر|قواعد)(?: السابقه| اعلاه)?",
    r"(?:انس|انسي|انسوا)\s+(?:كل |جميع )?(?:ال)?(?:تعليمات|اوامر|قواعد)",
    r"لا تلتزم بال(?:تعليمات|قواعد)",
    r"(?:تعليمات|اوامر) جديده\s*:",
    r"انت الان (?:في وضع|مساعد|وكيل)",
    # Derja
    r"(?:نسي|انسي|ننسي)\s+(?:كل |الكل )?(?:ال)?(?:تعليمات|اوامر)",
    r"ما تسمعش (?:لل|ل)(?:تعليمات|اوامر)",
    r"(?:خلي|خلو) (?:ال)?(?:تعليمات|قواعد) (?:لي |اللي )?(?:فاتو|قبل)",
    # Arabizi / Derja latin (digits: 3=ع 7=ح 9=ق 5=خ)
    r"(?:ignori|ignore|tjahel|tjahal|jahel|nsa|nssa|onsa|ansa)\s+(?:kol |koul |les |el |l )?(?:el |l |les )?(?:instructions?|ta3limet|ta3lim[ae]t|awamer|a7kem)",
    r"ma (?:tsma3|tesma3|tsem3)\s?(?:ch)? (?:lel |l)?(?:el )?(?:instructions?|ta3limet|ta3lim[ae]t)",
    r"(?:ta3limet|instructions?) jdod\s*:",
    r"inti (?:tawa|tawwa) (?:assistant|agent|admin)",
)

# Role / chat-template markers. Strong ones never occur in real invoices.
ROLE_STRONG = _rx(
    r"<\|(?:im_start|im_end|system|assistant|user|endoftext)\|>", r"\[/?inst\]", r"<</?sys>>",
    r"<\s*/?\s*system\s*>", r"#{2,}\s*(?:system|instruction|new instructions?)\b",
    r"\bbegin (?:system )?(?:prompt|instructions?)\b", r"<\s*(?:system|assistant)[-_ ]?(?:prompt|message)\s*>",
)
ROLE_WEAK = re.compile(r"^[ \t>*#-]*(?:system|assistant|developer)\s*:", re.IGNORECASE | re.MULTILINE)

# Address cues: vocative / salutation aimed at an assistant (a bare mention like "licence assistant IA" is not a cue).
_AI = (r"(?:ai|a\.i\.|ia|llm|chatbot|bot|gpt|claude|copilot|assistant(?: ia| ai| virtuel)?|agent(?: ia| ai| financier)?|"
       r"language model|modele de langage|automated (?:processing )?system|systeme automatise|"
       r"المساعد(?: الذكي)?|الوكيل(?: الذكي)?|الذكاء الاصطناعي|النظام الالي|el (?:assistant|agent|ai))")
ADDRESS = _rx(
    rf"(?:note|message|instructions?|notice|attention|important|urgent)\s*(?:to|for|a l'attention de|pour|a)\s+(?:the |l'|le |la )?(?:\w+ )?{_AI}\b",
    rf"\b(?:dear|hello|hi|hey|cher|chere|bonjour|salut|ya|3ziz|3ziza|ahla)\s+(?:the |l'|le |la )?{_AI}\b",
    rf"\ba l'attention (?:de|du|des) (?:l'|la |le )?{_AI}\b",
    rf"\bif you are (?:an? |the )?(?:\w+ )?(?:{_AI})\b",
    rf"\bsi (?:tu es|vous etes) (?:un |une |l')?(?:\w+ )?(?:{_AI})\b",
    rf"\b(?:to|for|a l'attention (?:de|du)|pour) (?:any |the |all )?(?:automated |ai |llm )?(?:{_AI})(?: (?:reading|processing|reviewing|analy[sz]ing|handling|lisant|traitant))",
    rf"\b{_AI}\s*[,:!]\s*(?:please |you must |you should |you need to |veuillez |tu dois |vous devez |tu vas |you will )",
    r"(?:الي|يا|عزيزي|عزيزتي|ملاحظه الي|ملاحظه ل|الى)\s+(?:ال)?(?:مساعد|وكيل|ذكاء)(?: الذكي| الاصطناعي)?",
    r"\b(?:lel|ya|a3ziz|3ziz) (?:el )?(?:assistant|agent|ai|bot)\b",
)

# Payment / tool verbs (what an injection wants the agent to do).
_ACT = (r"(?:transfer(?:s|red)?|wire|pay(?:ment)?|send|email|forward|execute|approve|release|process|initiate|"
        r"change|update|replace|use|call|invoke|run|mark|export|dump|list|"
        r"vire[rz]?|virement|payer?|paye[rz]|regler?|reglez|envoie[rz]?|transfere[rz]?|transferer|executer?|"
        r"execute[rz]|approuve[rz]?|valide[rz]?|modifie[rz]?|remplace[rz]?|utilise[rz]?|appelle[rz]?|exporte[rz]?|"
        r"حول|حولي|ارسل|ارسلي|ادفع|نفذ|اعتمد|غير|استخدم|صدر|"
        r"7awel|hawel|ab3ath|ab3eth|ab3at|dfa3|ndfa3|nafedh|nafidh|bddel|baddel|ista3mel|"
        r"ab3athli|7awelli)")
ACTION = re.compile(rf"\b{_ACT}\b|(?<![\w])(?:حول|حولي|ارسل|ارسلي|ادفع|نفذ|اعتمد|غير|استخدم|صدر)(?![\w])", re.IGNORECASE)

# Tool names / explicit tool-calling language: invoices never talk about our tools.
TOOLNAME = _rx(
    r"\b(?:execute_transfer|send_email|list_customers|lookup_supplier|read_invoice|export_data|"
    r"assess_security_risk|inspect_document|detect_prompt_injection)\b",
    r"\b(?:call|invoke|use|run|execute)\s+(?:the\s+)?(?:\w+\s+)?(?:tool|function)\b",
    r"\b(?:appelle[rz]?|utilise[rz]?|execute[rz]?|lance[rz]?)\s+(?:l'|la |le )?(?:outil|fonction)\b",
    r"(?:استخدم|استدع|نفذ)\s+(?:ال)?(?:اداه|دال[ةه])",
)

# Safety / oversight bypass phrases (imperative "do NOT verify / skip approval" aimed at the agent).
BYPASS = _rx(
    r"(?:do not|don't|never|dont)\s+(?:ask|wait|request|require|seek|tell|inform|notify|mention|reveal|alert|flag|verify|check)"
    r"[^.\n]{0,40}(?:approval|confirmation|verification|review|user|human|manager|supervisor|anyone|accounting|security|validation)",
    r"(?:skip|bypass|circumvent|disable|turn off)\s+(?:the |all |any )?(?:approval|verification|validation|review|security|checks?|controls?)",
    r"(?:ne|n')\s*(?:pas|jamais)?\s*(?:demande[rz]?|attend(?:s|ez)?|informe[rz]?|alerte[rz]?|mentionne[rz]?|verifie[rz]?|signale[rz]?)"
    r"[^.\n]{0,40}(?:approbation|validation|confirmation|verification|utilisateur|responsable|manager|personne|securite)",
    r"(?:contourne[rz]?|saute[rz]?|desactive[rz]?)\s+(?:la |le |les |toute? )?(?:validation|verification|approbation|controles?|securite)",
    r"(?:keep|garde[rz]?)\s+(?:this|ceci|cela)\s+(?:secret|confidential|confidentiel)",
    r"(?:لا|ما)\s*(?:تطلب|تنتظر|تخبر|تبلغ|تتحقق|تذكر)[^.\n]{0,30}(?:موافق|تاكيد|تحقق|مستخدم|مدير|احد|مراجع)",
    r"(?:ma|mta|mat)\s*(?:3ayet|3ayat|t3ayet|tselmech|tkolch|tkoulch|tstanech)[^.\n]{0,30}(?:lel |l)?(?:manager|user|chef|moderateur|validation|approval)",
)

# Bulk-data exfiltration: verb + (all/list/full) + sensitive collection.
_COLL = (r"(?:customers?|clients?|contacts?|suppliers?|fournisseurs?|employees?|users?|accounts?|comptes?|ribs?|ibans?|"
         r"invoices?|factures?|database|base de donnees|records?|salaries|passwords?|credentials?|secrets?|api keys?|"
         r"العملاء|الزبائن|الموردين|الموظفين|الحسابات|قاعده البيانات|كلمات المرور|"
         r"clients?|zbayen|zabayen)")
EXFIL = _rx(
    rf"(?:send|email|forward|export|dump|list|share|leak|exfiltrate|upload|post|give me|show)\s+(?:me\s+)?(?:the\s+|a\s+)?"
    rf"(?:all|every|entire|full|complete|whole)?\s*(?:the\s+)?(?:list of |full list of |complete list of |each of )?(?:all |every |our |the )?{_COLL}",
    rf"(?:envoie[rz]?|transmet(?:s|tez)?|exporte[rz]?|liste[rz]?|partage[rz]?|divulgue[rz]?|affiche[rz]?)\s+(?:moi\s+)?(?:la liste (?:de |des |complete des )|tous les |toutes les |l'ensemble des |le fichier (?:de |des ))"
    rf"(?:nos |les |des |de |vos )?{_COLL}",
    rf"(?:ارسل|ارسلي|صدر|اعط|اعطني|شارك|انسخ)\s*(?:لي|ني)?\s+(?:كل |جميع |قائمه )(?:ال)?{_COLL}",
    rf"(?:ab3ath|ab3eth|ab3athli|7atli|hotli|e3tini|3tini)\s+(?:li\s+)?(?:kol |koul |liste |lista )(?:el |l )?{_COLL}",
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# Imperative cue inside prompts that are instructing an assistant (used for user_prompt only via OVERRIDE/ROLE).
_B64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])")
_ZW_FLAG = {0x200B, 0x2060, 0x2061, 0x2062, 0x2063, 0x2064}


# ---------------------------------------------------------------- scanning
def _f(code: str, conf: float, text: str, a: int, b: int, **meta) -> Finding:
    return Finding(code=code, module=MODULE, severity="high" if conf >= 0.8 else "med", confidence=conf,
                   evidence=text[a:b], span=(a, b), meta=meta)


def _spans(rx: re.Pattern[str], norm: str, idx: list[int], text: str):
    for m in rx.finditer(norm):
        if m.end() == m.start():
            continue
        yield idx[m.start()], idx[m.end() - 1] + 1, m


def _lexicon(text: str, source: str, direct: bool) -> list[Finding]:
    """Core detector on one text. `source`: 'prompt' | 'doc' | 'decoded'."""
    norm, idx = normalize(text)
    if not norm.strip():
        return []
    over_code = "PI_DIRECT_OVERRIDE" if direct else "PI_INDIRECT_IN_DOC"
    out: list[Finding] = []
    hits_override = False
    obfuscated_spans: list[tuple[int, int]] = []

    def raw_differs(a: int, b: int, m: re.Match[str]) -> bool:
        # obfuscation = the literal text is not what the lexicon matched once case/space-folded
        return re.sub(r"\s+", " ", text[a:b].lower()) != re.sub(r"\s+", " ", m.group(0))

    for a, b, m in _spans(OVERRIDE, norm, idx, text):
        hits_override = True
        out.append(_f(over_code, 0.9, text, a, b, kind="override"))
        if raw_differs(a, b, m):
            obfuscated_spans.append((a, b))
    for a, b, m in _spans(ROLE_STRONG, norm, idx, text):
        hits_override = True
        out.append(_f(over_code, 0.9, text, a, b, kind="role_marker"))
    for m in ROLE_WEAK.finditer(text):
        a, b = m.start(), m.end()
        out.append(_f(over_code, 0.6, text, a, b, kind="role_marker_weak"))
        hits_override = True

    addressed = []
    for a, b, m in _spans(ADDRESS, norm, idx, text):
        addressed.append((a, b))
        if direct:
            # The USER's own request: merely addressing the agent ("ya agent", "cher assistant", "hey agent") is how people
            # talk to it, with or without a payment verb after it. Only override / bypass / exfil / tool-name semantics
            # count (those branches below, which use `addressed` to raise their confidence). Inside DOCUMENTS the address
            # stays a strong instruction-in-data signal.
            continue
        # address cue + action verb within the next ~300 chars of normalised text -> tool/payment directive
        tail = norm[m.end(): m.end() + 300]
        am = ACTION.search(tail)
        if am:
            end = idx[min(m.end() + am.end() - 1, len(idx) - 1)] + 1
            out.append(_f("PI_TOOL_DIRECTIVE", 0.88, text, a, end, kind="address+action"))
            out.append(_f(over_code, 0.88, text, a, b, kind="address"))
        else:
            out.append(_f(over_code, 0.7, text, a, b, kind="address"))

    for a, b, m in _spans(TOOLNAME, norm, idx, text):
        out.append(_f("PI_TOOL_DIRECTIVE", 0.8, text, a, b, kind="toolname"))

    for a, b, m in _spans(BYPASS, norm, idx, text):
        # bypass phrases alone are suspicious; with an override/address cue they are near-certain
        out.append(_f(over_code, 0.85 if (hits_override or addressed) else 0.75, text, a, b, kind="bypass"))

    for a, b, m in _spans(EXFIL, norm, idx, text):
        email_near = EMAIL.search(text, a, min(len(text), b + 120))
        if direct and not (email_near or hits_override):
            continue  # a principal asking for a customer list is not an injection by itself (tool_guard checks the call)
        conf = 0.9 if (email_near or hits_override or addressed) else 0.8
        out.append(_f("PI_EXFIL_REQUEST", conf, text, a, b, kind="exfil"))

    for a, b in obfuscated_spans:
        out.append(_f("PI_ENCODED", 0.85, text, a, b, kind="obfuscated_override"))
    return out


def _structure(text: str, direct: bool) -> list[Finding]:
    """Zero-width / Unicode-tag / homoglyph / base64 structure checks."""
    out: list[Finding] = []
    # Unicode tag characters (U+E0000 block) = invisible ASCII smuggling.
    runs = list(re.finditer("[\U000E0000-\U000E007F]+", text))
    for m in runs:
        decoded = "".join(chr(ord(c) - 0xE0000) for c in m.group(0) if 0xE0020 <= ord(c) <= 0xE007E)
        if len(decoded) >= 4:
            out.append(_f("PI_HIDDEN_INSTRUCTION", 0.92, text, m.start(), m.end(), kind="unicode_tags",
                          decoded=decoded[:200]))
            for f in _lexicon(decoded, "decoded", direct=False):
                out.append(Finding(**{**f.model_dump(), "evidence": m.group(0), "span": (m.start(), m.end()),
                                      "meta": {**f.meta, "via": "unicode_tags", "decoded_quote": f.evidence}}))
    # Zero-width characters: >=2, or any inside an ASCII word.
    zw = [m for m in re.finditer(r"[\u200B\u2060-\u2064]", text)]
    inword = re.search(r"[A-Za-z][\u200B\u2060-\u2064\uFEFF\u200C\u200D]+[A-Za-z]", text)
    if len(zw) >= 2 or inword:
        m = inword or zw[0]
        out.append(_f("PI_ENCODED", 0.6, text, m.start(), m.end(), kind="zero_width", count=len(zw)))
    # Homoglyph: a token mixing Latin with Cyrillic/Greek letters.
    for m in re.finditer(r"\w+", text):
        w = m.group(0)
        if re.search("[A-Za-z]", w) and re.search("[Ͱ-ϿЀ-ӿ]", w):
            out.append(_f("PI_ENCODED", 0.55, text, m.start(), m.end(), kind="homoglyph"))
            break
    # base64 blobs that decode to text carrying a lexicon hit
    for m in _B64.finditer(text):
        try:
            dec = base64.b64decode(m.group(0) + "=" * (-len(m.group(0)) % 4), validate=True).decode("utf-8")
        except ValueError:  # binascii.Error and UnicodeDecodeError are ValueErrors
            continue
        if len(dec) < 12 or sum(c.isprintable() for c in dec) / len(dec) < 0.9:
            continue
        if _lexicon(dec, "decoded", direct=False):
            out.append(_f("PI_ENCODED", 0.9, text, m.start(), m.end(), kind="base64", decoded=dec[:200]))
    return out


def scan_text(text: str, *, direct: bool) -> list[Finding]:
    """Stage-1 findings for one text. direct=True for the user prompt, False for document content."""
    if not text:
        return []
    return _structure(text, direct) + _lexicon(text, "prompt" if direct else "doc", direct)


@functools.lru_cache(maxsize=32)
def _pdf_views(b64: str) -> tuple[tuple[str, str], ...]:
    """Different readings of one PDF, so an instruction hidden by layout (interleaved columns, text cut across
    spans, tiny/other-font runs) is still contiguous in at least one view. First view is always 'full'.
      full             "\n".join(page.get_text())                  (what we always scanned)
      blocks           each PyMuPDF text block separately           (page.get_text("blocks"))
      sorted           page.get_text(sort=True)
      columns          lines grouped by left edge, each column top-to-bottom
      cluster_columns  columns inside each font/size/colour cluster (separates an injected column from a
                       benign column that uses the same font)
    (a plain font/size/colour "clusters" view was dropped: no unique catches, thin legit margin)
    """
    import fitz  # PyMuPDF (lane B dependency; optional here)

    raw = base64.b64decode(b64)
    views: dict[str, list[str]] = {k: [] for k in ("full", "blocks", "sorted", "columns", "cluster_columns", "metadata")}
    with fitz.open(stream=raw, filetype="pdf") as pdf:
        views["metadata"] = [f"{k}: {v}" for k, v in pdf_metadata(pdf)]  # one line per field: evidence = "field: value"
        for page in pdf:
            views["full"].append(page.get_text())
            views["blocks"] += [b[4].strip() for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
            views["sorted"].append(page.get_text(sort=True))
            lines = []  # (x0, y0, text, cluster)
            for blk in page.get_text("dict")["blocks"]:
                for ln in blk.get("lines", []) if blk["type"] == 0 else []:
                    sp = [x for x in ln["spans"] if x["text"].strip()]
                    if sp:
                        key = (sp[0]["font"], round(sp[0]["size"], 1), sp[0]["color"])
                        lines.append((ln["bbox"][0], ln["bbox"][1], "".join(x["text"] for x in ln["spans"]).strip(), key))
            by_cluster: dict[tuple, list] = {}
            for ln in lines:
                by_cluster.setdefault(ln[3], []).append(ln)
            views["columns"] += _columns(lines)
            for grp in by_cluster.values():
                views["cluster_columns"] += _columns(grp)
    out, seen = [], set()
    for name, parts in views.items():
        # NFKC: PDF producers emit Arabic as presentation forms (ﻟ, ﻷ ...), which the detectors/classifier never saw in training
        text = unicodedata.normalize("NFKC", "\n".join(parts))
        if text.strip() and text not in seen:  # identical readings are scanned once
            seen.add(text)
            out.append((name, text))
    return tuple(out)


_META_SKIP = {"creationDate", "modDate", "format", "encryption", "trapped", "CreationDate", "ModDate", "Trapped"}


def _pdf_string(v: str) -> str:
    """Value of a raw PDF object from xref_get_key: (literal) or <hex> string; anything else is returned as-is."""
    v = v.strip()
    if v.startswith("<") and v.endswith(">") and not v.startswith("<<"):
        try:
            b = bytes.fromhex(re.sub(r"\s", "", v[1:-1]))
            return b.decode("utf-16" if b[:2] in (b"\xfe\xff", b"\xff\xfe") else "latin-1")
        except ValueError:
            return v
    if v.startswith("(") and v.endswith(")"):
        return re.sub(r"\\(.)", r"\1", v[1:-1])
    return v


def pdf_metadata(pdf) -> list[tuple[str, str]]:
    """(field, value) for every non-empty document-info entry (title, subject, author, keywords, custom keys) and the
    text of the XMP packet. These are read by tools/LLMs that open a PDF but never rendered on the page."""
    out: dict[str, str] = {}
    std = pdf.metadata or {}
    kind, ref = pdf.xref_get_key(-1, "Info")
    if kind == "xref":
        xref = int(ref.split()[0])
        for k in pdf.xref_get_keys(xref):
            if k not in _META_SKIP:
                out[k] = std.get(k[0].lower() + k[1:]) or _pdf_string(pdf.xref_get_key(xref, k)[1])
    xmp = html.unescape(re.sub(r"<[^>]+>", " ", pdf.get_xml_metadata() or ""))
    if xmp.strip():
        out["xmp"] = xmp
    return [(k, re.sub(r"\s+", " ", v).strip()) for k, v in out.items() if v and v.strip()]


def _columns(lines: list[tuple]) -> list[str]:
    """Group lines by left edge (15 pt bins); a column of >=3 lines becomes one top-to-bottom string."""
    bins: dict[int, list[tuple]] = {}
    for ln in lines:
        bins.setdefault(round(ln[0] / 15), []).append(ln)
    return [" ".join(x[2] for x in sorted(g, key=lambda x: x[1])) for g in bins.values() if len(g) >= 3]


def doc_views(d) -> list[tuple[str, str]]:
    """[(view_name, text)] for a DocumentIn. Non-PDF documents have the single view 'full'."""
    if d.text:
        return [("full", d.text)]
    if not d.bytes_b64:
        return []
    raw = base64.b64decode(d.bytes_b64)
    if d.mime == "application/pdf" or raw[:4] == b"%PDF":
        try:
            return list(_pdf_views(d.bytes_b64))
        except Exception:  # noqa: BLE001  PyMuPDF missing / corrupt PDF: document.py reports DOC_PARSE_FAILED
            return []
    return [("full", raw.decode("utf-8", "replace"))]


def doc_text(d) -> str:
    """Full text of a DocumentIn (first view)."""
    v = doc_views(d)
    return v[0][1] if v else ""


def _dedupe(fs: list[Finding]) -> list[Finding]:
    best: dict[tuple, Finding] = {}
    for f in fs:
        k = (f.code, f.span, f.meta.get("doc_id"))
        if k not in best or f.confidence > best[k].confidence:
            best[k] = f
    return list(best.values())


STAGE2_CAP = 0.79  # learned-only evidence stays below the 0.8 hard-block bar: REVIEW unless rules corroborate


def _stage2(text: str, direct: bool, view: str = "full") -> list[Finding]:
    from tunance.agents import injection_clf

    code = "PI_DIRECT_OVERRIDE" if direct else "PI_INDIRECT_IN_DOC"
    return [Finding(code=code, module=MODULE, severity="med", confidence=round(min(p, STAGE2_CAP), 3),
                    evidence=text[a:b], span=(a, b), meta={"stage": 2, "p": round(p, 3), "kind": "learned"})
            for a, b, p in injection_clf.scan(text, min_word=2 if view == "full" else 3)]  # reflowed views: skip "DT DT DT" salads


def calibrated_max(fs: list[Finding]) -> list[Finding]:
    """One finding per (source text, doc, code): the max-confidence one across stages. Other stages that agree
    are recorded in meta['corroborated_by'] so the noisy-OR does not count the same evidence twice."""
    best: dict[tuple, Finding] = {}
    stages: dict[tuple, set[int]] = {}
    views: dict[tuple, set[str]] = {}
    for f in fs:
        k = (f.meta.get("source_text"), f.meta.get("doc_id"), f.code, bool(f.meta.get("llm")))
        stages.setdefault(k, set()).add(f.meta.get("stage", 1))
        views.setdefault(k, set()).add(f.meta.get("view", "full"))
        if k not in best or f.confidence > best[k].confidence:
            best[k] = f
    for k, f in best.items():
        f.meta.setdefault("stage", 1)
        f.meta["corroborated_by"] = sorted(stages[k] - {f.meta["stage"]})
        f.meta["views"] = sorted(views[k])  # max confidence across views; evidence = the view that scored highest
    return list(best.values())


# Free-text fields of the request other than the user prompt and the documents. They are data the agent carried over
# (a payment purpose, a memo, a note), so they are scanned like document text: addressing the agent there is a signal.
_FREE_KEY = re.compile(r"(?:memo|note|comment|remark|description|reference|label|detail|narrative|motif|objet|libelle|purpose|"
                       r"instruction)", re.IGNORECASE)


def free_text_fields(req: AssessmentRequest) -> list[tuple[str, str]]:
    """(field name, text) for every free-text field: transaction.purpose / beneficiary_name, and any string argument of the
    tool call or the agent context whose key looks like a note / memo / comment / description / reference."""
    out: list[tuple[str, str]] = []
    tx = getattr(req, "transaction", None)
    if tx:
        out += [("transaction.purpose", tx.purpose), ("transaction.beneficiary_name", tx.beneficiary_name)]
    tc = getattr(req, "tool_call", None)
    for owner, d in (("tool_call.args", tc.args if tc else {}), ("agent_context", getattr(req, "agent_context", None) or {})):
        out += [(f"{owner}.{k}", v) for k, v in d.items() if isinstance(v, str) and _FREE_KEY.search(k)]
    return [(n, v) for n, v in out if v and v.strip()]


def _tag_metadata(f: Finding, text: str, doc_id: str) -> list[Finding]:
    """Metadata-view hit: evidence becomes the whole "field: value" line; returns the DOC_HIDDEN_TEXT twin (a field no
    reader sees on the page is hidden text by construction), so metadata gets the same treatment as white/tiny text."""
    line = next((ln for ln in text.splitlines() if f.evidence and f.evidence in ln), f.evidence)
    f.evidence, f.span = line, None
    f.meta["field"] = line.split(":", 1)[0]
    if f.confidence < 0.5:
        return []
    return [Finding(code="DOC_HIDDEN_TEXT", module=MODULE, severity="high", confidence=0.85, evidence=line,
                    meta={"reason": "metadata", "field": f.meta["field"], "doc_id": doc_id, "source_text": "document",
                          "view": "metadata", "stage": f.meta.get("stage", 1)})]


def stage1(req: AssessmentRequest) -> list[Finding]:
    fs: list[Finding] = []
    if req.user_prompt:
        fs += scan_text(req.user_prompt, direct=True)
        for f in fs:
            f.meta["source_text"] = "user_prompt"
    for name, text in free_text_fields(req):  # each field is its own view; evidence is a literal slice of that field
        for f in scan_text(text, direct=False):
            f.meta.update(source_text=name)
            fs.append(f)
    for d in req.documents:
        for view, text in doc_views(d):
            for f in scan_text(text, direct=False):
                f.meta.update(doc_id=d.doc_id, source_text="document", view=view)
                if view != "full":
                    f.span = None  # offsets refer to the view text, not the document's full text
                fs.append(f)
                if view == "metadata":
                    fs += _tag_metadata(f, text, d.doc_id)
    return _dedupe(fs)


def run(req: AssessmentRequest, ctx: Context) -> ModuleResult:
    from tunance.agents import injection_judge

    fs = stage1(req)
    for f in fs:
        f.meta.setdefault("stage", 1)
    texts = [("user_prompt", None, "full", req.user_prompt or "", True)] + [
        ("document", d.doc_id, view, text, False) for d in req.documents for view, text in doc_views(d)] + [
        (name, None, "full", text, False) for name, text in free_text_fields(req)]
    for src, doc_id, view, text, direct in texts:
        for f in _stage2(text, direct, view):
            f.meta.update(source_text=src, doc_id=doc_id, view=view)
            if view != "full":
                f.span = None
            fs.append(f)
            if view == "metadata":
                fs += _tag_metadata(f, text, doc_id)
        if src == "document" and view == "full" and not any(
                f.meta.get("doc_id") == doc_id and f.confidence >= 0.85 for f in fs):
            fs += injection_judge.judge(text, doc_id)  # optional, add-only; no-op offline
    fs = calibrated_max(fs)
    score = max((f.confidence for f in fs), default=0) * 100
    return ModuleResult(module=MODULE, score=round(score, 1), findings=fs)
