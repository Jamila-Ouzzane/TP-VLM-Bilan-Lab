"""Ground-truth reference built from the PDF text layer (evaluation only).

The VLMs never see this: they only receive masked PNGs. The text layer gives every word with
its coordinates; we rebuild the table (rows by y, columns by the table's vertical rules) and
store one record per row of the bilan. Amounts are kept as Decimal strings in the printed
unit (no conversion).

Usage:  python -m src.reference
"""
from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal

import cv2
import numpy as np
import pymupdf

from .config import DPI, IMG_DIR, OUT_DIR, PDF_DIR

AMOUNT_RE = re.compile(r"^-?[\d ]+,\d{2}$")
ACTIF_COLS = ["brut_N", "amort_prov_N", "net_N", "net_N1"]
PASSIF_COLS = ["net_N", "net_N1"]
MASSES = {"A.I.": "actif_immobilise", "A.C.": "actif_circulant", "F.P.": "financement_permanent",
          "P.C.": "passif_circulant", "T.": "tresorerie"}


def vertical_rules_pt(gray: np.ndarray, zoom: float) -> list[float]:
    bw = cv2.adaptiveThreshold(255 - gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, -2)
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, gray.shape[0] // 6))
    ver = cv2.morphologyEx(bw, cv2.MORPH_OPEN, k)
    cols = np.where((ver > 0).sum(axis=0) > gray.shape[0] * 0.3)[0]
    xs, last = [], -10
    for x in cols:
        if x - last > 3:
            xs.append(x / zoom)
        last = x
    return xs


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def to_decimal(txt: str) -> str:
    return str(Decimal(txt.replace(" ", "").replace(",", ".")))


def parse_page(page: pymupdf.Page, gray: np.ndarray) -> dict:
    zoom = DPI / 72
    rules = vertical_rules_pt(gray, zoom)
    words = page.get_text("words")
    text = page.get_text()
    nature = "actif" if "ACTIF )" in text else "passif"
    cols = ACTIF_COLS if nature == "actif" else PASSIF_COLS
    # rules: [left, masse|label, (label|amounts)..., right]; amount columns = last len(cols) gaps
    edges = rules[-(len(cols) + 1):]
    label_left = rules[1]
    # first rubrique line ("IMMOBILISATIONS..." / "CAPITAUX...") = first word of the label
    # column below the column header (the header itself only holds "ACTIF"/"PASSIF")
    header_y = max(w[3] for w in words if w[4] in ("BRUT", "NET", "EXERCICE", "PREC.", "ACTIF", "PASSIF") and 75 < w[1] < 105)
    table_top = header_y + 2

    # group words into lines by y centre
    lines: list[list] = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        yc = (w[1] + w[3]) / 2
        if yc < table_top:
            continue
        if lines and abs(lines[-1][0] - yc) < 3:
            lines[-1][1].append(w)
        else:
            lines.append([yc, [w]])

    rows = []
    for yc, ws in lines:
        ws.sort(key=lambda w: w[0])
        label = [w[4] for w in ws if label_left <= w[0] < edges[0] - 2]
        values = {}
        for c, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
            txt = " ".join(w[4] for w in ws if a <= (w[0] + w[2]) / 2 < b)
            if txt:
                values[cols[c]] = to_decimal(txt) if AMOUNT_RE.match(txt) else txt
        lab = " ".join(label).strip()
        if not lab and not values:
            continue
        if not lab:  # amounts slightly offset from their label line: attach to previous row
            if rows:
                rows[-1]["valeurs"].update(values)
            continue
        rows.append({"y": round(yc, 1), "libelle": lab, "valeurs": values})

    # row typing + hierarchy
    out, rubrique = [], None
    for r in rows:
        lab = r["libelle"]
        m = re.search(r"\(\s*([A-I])\s*\)", lab)
        if lab.upper().startswith("TOTAL"):
            # NB: the passif grand total is printed "TOTAL l+II+III" (lower-case L) -> normalise
            roman = lab.split("(")[0].upper().replace("TOTAL", "").replace("L", "I")
            typ, code = "total", "TOTAL_" + re.sub(r"[^IV+]", "", roman)
        elif lab.startswith("*"):
            typ, code = "poste", None
        else:
            typ, code = "rubrique", (m.group(1) if m else ("T" if "TRESORERIE" in lab.upper() else None))
        clean_lab = re.sub(r"\(\s*[A-I]\s*\)", "", lab).lstrip("* ").strip()
        clean_lab = re.sub(r"\s+", " ", clean_lab)
        if typ == "rubrique":
            rubrique = clean_lab
        if out and out[-1]["code"] == "TOTAL_I+II+III":
            break  # footnotes below the grand total
        out.append({"type": typ, "code": code, "libelle": clean_lab,
                    "rubrique": rubrique if typ == "poste" else (clean_lab if typ == "rubrique" else None),
                    "y_pt": r["y"], **{c: r["valeurs"].get(c) for c in cols}})
    # masse by block: rows between totals
    block_masses = {"actif": ["actif_immobilise", "actif_circulant", "tresorerie", None],
                    "passif": ["financement_permanent", "passif_circulant", "tresorerie", None]}[nature]
    b = 0
    for r in out:
        r["masse"] = block_masses[min(b, 3)] if r["code"] != "TOTAL_I+II+III" else None
        if r["type"] == "total":
            b += 1
    date = re.search(r"CLOS LE\s*:\s*(\d{2}/\d{2}/\d{4})", text)
    return {"nature": nature, "exercice_clos": date.group(1) if date else None,
            "colonnes": cols, "lignes": out}


def build(pdf_path) -> dict:
    doc = pymupdf.open(pdf_path)
    pages = []
    for page in doc:
        g = cv2.imread(str(IMG_DIR / pdf_path.stem / "masked" / f"page_{page.number + 1:02d}.png"), 0)
        pages.append(parse_page(page, g))
    ref = {"document": pdf_path.stem, "source": "PDF text layer (evaluation only)",
           "unite": "as printed (unit not stated on the document)", "pages": pages}
    return ref


if __name__ == "__main__":
    ref = build(PDF_DIR / "bilan_group_9.pdf")
    (OUT_DIR / "reference").mkdir(exist_ok=True, parents=True)
    path = OUT_DIR / "reference" / "bilan_group_9_reference.json"
    path.write_text(json.dumps(ref, indent=2, ensure_ascii=False), encoding="utf-8")
    for p in ref["pages"]:
        n_val = sum(1 for l in p["lignes"] for c in p["colonnes"] if l[c])
        print(p["nature"], p["exercice_clos"], "rows:", len(p["lignes"]), "non-empty cells:", n_val)
        for l in p["lignes"]:
            print(f"  {l['type']:8} {str(l['code']):16} {str(l['masse'])[:12]:12} {l['libelle'][:48]:48}",
                  [l[c] for c in p["colonnes"]])
    print("->", path)
