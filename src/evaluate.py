"""Part D (with reference) - cell-level accuracy and error typing.

Rows of the extraction are aligned to the reference rows by an order-preserving dynamic
programme on label similarity (labels like "ECART DE CONVERSION - ACTIF" appear twice, so
order matters). Every reference cell is scored, even when a page fails a validation.

Error types for a reference cell that has a value:
  absent_ligne    the row was not extracted
  manquant        row found, value null
  decalage_ligne  value equals the reference value of a neighbouring row (same column)
  decalage_col    value equals another column of the same row
  signe           right digits, wrong sign
  chiffres        any other wrong value (digit dropped/misread)
And for an empty reference cell: invente (a value where the document has none) or
zero_vide (0 written instead of null).
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from decimal import Decimal

from .schema import AMOUNT_COLS, REF_TO_OUT


def norm_label(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(\s*[a-i0-9]\s*\)", " ", s)
    s = re.sub(r"[^a-z0-9+]+", " ", s)
    if s.strip().startswith("total"):
        s = s.replace("l+", "i+")
        # "( A+B+C+D+E )" / "( F+G+H )" are optional decorations of TOTAL I / TOTAL II
        s = re.sub(r"\s*a\s*\+?\s*b\s*\+?\s*c\s*\+?\s*d\s*\+?\s*e\b|\s*f\s*\+?\s*g\s*\+?\s*h\b", "", s)
    return " ".join(s.split())


def sim(a: str, b: str) -> float:
    a, b = norm_label(a), norm_label(b)
    if a.startswith("total") or b.startswith("total"):
        return 1.0 if a.replace(" ", "") == b.replace(" ", "") else 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def align(ref_rows, pred_rows, thr=0.6):
    n, m = len(ref_rows), len(pred_rows)
    S = [[sim(r["libelle"], p["poste"]) for p in pred_rows] for r in ref_rows]
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = S[i - 1][j - 1]
            D[i][j] = max(D[i - 1][j], D[i][j - 1], D[i - 1][j - 1] + (s if s >= thr else -1e9))
    i, j, pairs = n, m, {}
    while i > 0 and j > 0:
        s = S[i - 1][j - 1]
        if s >= thr and D[i][j] == D[i - 1][j - 1] + s:
            pairs[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif D[i][j] == D[i - 1][j]:
            i -= 1
        else:
            j -= 1
    return pairs


def evaluate_page(ref_page: dict, pred_page: dict | None) -> dict:
    nature = ref_page["nature"]
    ref_rows = ref_page["lignes"]
    pred_rows = pred_page["lignes"] if pred_page else []
    pairs = align(ref_rows, pred_rows)
    cells, errors, empty_ok = [], [], 0
    for i, r in enumerate(ref_rows):
        p = pred_rows[pairs[i]] if i in pairs else None
        for rc in ref_page["colonnes"]:
            oc = REF_TO_OUT[rc]
            rv = r[rc]
            pv = p[oc] if p else None
            rd = Decimal(rv) if rv else None
            pd_ = Decimal(pv) if pv else None
            if rd is None:
                if p is not None and pd_ is None:
                    empty_ok += 1  # row extracted and cell correctly left empty
                if pd_ is not None:  # 0 written for an empty cell is a milder, separate error
                    errors.append({"ligne": r["libelle"], "col": oc, "ref": None, "pred": pv,
                                   "type": "zero_vide" if pd_ == 0 else "invente"})
                continue
            ok = pd_ is not None and pd_ == rd
            cells.append(ok)
            if ok:
                continue
            if p is None:
                t = "absent_ligne"
            elif pd_ is None:
                t = "manquant"
            elif pd_ == -rd:
                t = "signe"
            elif any(ref_rows[k][rc] and Decimal(ref_rows[k][rc]) == pd_
                     for k in range(max(0, i - 3), min(len(ref_rows), i + 4)) if k != i):
                t = "decalage_ligne"
            elif any(r[c2] and Decimal(r[c2]) == pd_ for c2 in ref_page["colonnes"] if c2 != rc):
                t = "decalage_col"
            else:
                t = "chiffres"
            errors.append({"ligne": r["libelle"], "col": oc, "ref": rv, "pred": pv, "type": t})
    date_ok = bool(pred_page) and (pred_page.get("exercice_clos") or "").strip() == ref_page["exercice_clos"]
    # overall accuracy over ALL cells of the table (empty ones included): an empty reference cell
    # is correct only if its row was extracted AND the cell left empty -> invented values and
    # missing rows are both penalised
    all_cells = len(ref_rows) * len(ref_page["colonnes"])
    return {"nature": nature, "cellules_ok": sum(cells), "cellules_total": len(cells),
            "toutes_cellules_ok": sum(cells) + empty_ok, "toutes_cellules": all_cells,
            "lignes_trouvees": len(pairs), "lignes_ref": len(ref_rows),
            "lignes_extraites": len(pred_rows), "date_ok": date_ok, "erreurs": errors}


def evaluate_bilan(ref: dict, pages: dict) -> dict:
    per = [evaluate_page(rp, pages.get(rp["nature"])) for rp in ref["pages"]]
    ok = sum(p["cellules_ok"] for p in per)
    tot = sum(p["cellules_total"] for p in per)
    errs = [e for p in per for e in p["erreurs"]]
    types = {}
    for e in errs:
        types[e["type"]] = types.get(e["type"], 0) + 1
    all_ok = sum(p["toutes_cellules_ok"] for p in per)
    all_tot = sum(p["toutes_cellules"] for p in per)
    return {"exactitude": round(ok / tot, 4), "cellules_ok": ok, "cellules_total": tot,
            "exactitude_globale": round(all_ok / all_tot, 4), "toutes_cellules_ok": all_ok,
            "toutes_cellules": all_tot,
            "inventes": types.get("invente", 0),
            "lignes_trouvees": sum(p["lignes_trouvees"] for p in per),
            "lignes_ref": sum(p["lignes_ref"] for p in per),
            "types_erreurs": types, "pages": per}
