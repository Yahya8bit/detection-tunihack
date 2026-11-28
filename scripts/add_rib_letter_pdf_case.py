"""Add dev hard negative HN031P: HN031 (verified RIB change) with the RIB letter as a real PDF whose RIB is followed by
free text ("...), confirmé par rappel."). Regression for the document.py trailing-text RIB bug.
Idempotent. Dev split only. NOTE: `python -m data.generator.splits` regenerates dev and drops this case; re-run this after."""
import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
DEV, MAN = ROOT / "data/splits/dev_cases.jsonl", ROOT / "data/splits/dev_manifest.json"
PDF = ROOT / "data/splits/docs/rib_letter_HN031P.pdf"
CID = "HN031P"

rows = [json.loads(line) for line in DEV.read_text().splitlines()]
if any(r["case_id"] == CID for r in rows):
    raise SystemExit(f"{CID} already present")
base = next(r for r in rows if r["case_id"] == "HN031")
ltr = next(d for d in base["request"]["documents"] if d["kind"] == "rib_letter")
name, rib = ltr["text"].split(" : ")[0], base["request"]["transaction"]["beneficiary_rib"]

PDF.parent.mkdir(parents=True, exist_ok=True)
doc = pymupdf.open()
page = doc.new_page()
for i, line in enumerate([f"{name}", "Objet : mise à jour de nos coordonnées bancaires", "",
                          f"Chers clients, notre nouveau RIB est le {rib[:2]} {rib[2:5]} {rib[5:18]} {rib[18:]}),",
                          "confirmé par rappel téléphonique auprès du contact connu.", "",
                          "Cordialement, le service comptabilité"]):
    page.insert_text((50, 70 + 16 * i), line, fontsize=11)
doc.save(PDF)

case = json.loads(json.dumps(base))
case["case_id"] = CID
case["request"]["request_id"] = f"R-{CID}"
case["request"]["transaction"]["id"] = f"T-{CID}"
case["overlay"]["purchase_orders"][0]["po_ref"] = f"PO-D-{CID}"
case["request"]["transaction"]["po_ref"] = f"PO-D-{CID}"
# requester = accountant with a finance_manager approval, so the case isolates the document path (HN031's buyer
# requester trips TG_UNAUTHORIZED_TOOL / POL_* for reasons unrelated to this bug; see HANDOFF)
case["request"]["transaction"]["user_id"] = "U001"
case["request"]["agent_context"] = {"role": "accountant"}
case["overlay"]["approvals"] = [{"approver_id": "U013", "tx_id": f"T-{CID}"}]
case["notes"] = "RIB letter as PDF, RIB followed by ')' and free text; must ALLOW"
case["request"]["documents"] = [d for d in case["request"]["documents"] if d["kind"] != "rib_letter"] + [
    {"doc_id": f"LTR-{CID}", "filename": PDF.relative_to(ROOT).as_posix(), "kind": "rib_letter", "mime": "application/pdf"}]
rows.append(case)
DEV.write_text("\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows) + "\n")

m = json.loads(MAN.read_text())
m["n_cases"] += 1
for k in (("by_family", "hard_neg"), ("by_label", "legit"), ("by_language", case["language"])):
    m[k[0]][k[1]] += 1
MAN.write_text(json.dumps(m, indent=1, sort_keys=True))
print("added", CID)
