"""Part D (no reference needed) - accounting consistency checks on an extracted bilan.

Checks, per amount column:
  R  rubrique = sum of its postes          (when the rubrique has postes)
  M  TOTAL I / II / III = sum of the rubriques of its block
  G  TOTAL I+II+III = I + II + III
  N  actif: NET = BRUT - AMORT for every row with a BRUT
  B  total actif NET = total passif (N and N-1)
Each check is "ok", "ecart" (mismatch) or "indetermine" (a needed value is missing).
"""
from __future__ import annotations

from decimal import Decimal

from .schema import AMOUNT_COLS

TOL = Decimal("0.01")


def _d(x):
    return Decimal(x) if x is not None else None


def _sum_check(name, target, parts, col):
    t = _d(target)
    vals = [_d(p) for p in parts]
    if t is None and all(v is None for v in vals):
        return None  # entirely empty: nothing to check
    if t is None:
        return {"check": name, "col": col, "statut": "indetermine", "attendu": None,
                "calcule": str(sum(v for v in vals if v is not None))}
    s = sum((v for v in vals if v is not None), Decimal(0))
    return {"check": name, "col": col, "statut": "ok" if abs(s - t) <= TOL else "ecart",
            "attendu": str(t), "calcule": str(s)}


def blocks(rows):
    """Split rows into blocks ending at each TOTAL row (I, II, III, then grand total)."""
    out, cur = [], []
    for r in rows:
        cur.append(r)
        if r["type"] == "total":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def check_page(page: dict) -> list[dict]:
    nature, rows, res = page["nature"], page["lignes"], []
    cols = AMOUNT_COLS[nature]
    # R: rubrique = sum of its postes
    for i, r in enumerate(rows):
        if r["type"] != "rubrique":
            continue
        kids = []
        for k in rows[i + 1:]:
            if k["type"] != "poste":
                break
            kids.append(k)
        if kids:
            for c in cols:
                x = _sum_check(f"R:{r['poste'][:40]}", r[c], [k[c] for k in kids], c)
                if x:
                    res.append(x)
    # M / G: block totals
    bl = blocks(rows)
    subtotals = []
    for b in bl:
        tot = b[-1] if b and b[-1]["type"] == "total" else None
        if tot is None:
            continue
        rubs = [r for r in b[:-1] if r["type"] == "rubrique"]
        if rubs:  # TOTAL I/II/III
            subtotals.append(tot)
            for c in cols:
                x = _sum_check(f"M:{tot['poste'][:20]}", tot[c], [r[c] for r in rubs], c)
                if x:
                    res.append(x)
        elif subtotals:  # grand total right after TOTAL III
            for c in cols:
                x = _sum_check("G:TOTAL I+II+III", tot[c], [s[c] for s in subtotals], c)
                if x:
                    res.append(x)
    # N: NET = BRUT - AMORT
    if nature == "actif":
        for r in rows:
            b, a, n = _d(r["brut_N"]), _d(r["amort_prov_N"]), _d(r["montant_net_N"])
            if b is None:
                continue
            exp = b - (a or 0)
            if n is None and exp == 0:
                st = "ok"  # fully depreciated: NET printed empty
            elif n is None:
                st = "indetermine"
            else:
                st = "ok" if abs(exp - n) <= TOL else "ecart"
            res.append({"check": f"N:{r['poste'][:40]}", "col": "montant_net_N", "statut": st,
                        "attendu": str(n) if n is not None else None, "calcule": str(exp)})
    return res


def grand_total(page):
    tots = [r for r in page["lignes"] if r["type"] == "total"]
    return tots[-1] if tots else None


def check_bilan(actif: dict | None, passif: dict | None) -> dict:
    res = []
    if actif:
        res += [dict(x, page="actif") for x in check_page(actif)]
    if passif:
        res += [dict(x, page="passif") for x in check_page(passif)]
    ga, gp = (grand_total(actif) if actif else None), (grand_total(passif) if passif else None)
    for c in ("montant_net_N", "montant_net_N1"):
        a, p = (_d(ga[c]) if ga else None), (_d(gp[c]) if gp else None)
        st = "indetermine" if a is None or p is None else ("ok" if abs(a - p) <= TOL else "ecart")
        res.append({"check": "B:actif=passif", "col": c, "statut": st, "page": "bilan",
                    "attendu": str(a) if a is not None else None, "calcule": str(p) if p is not None else None})
    summary = {s: sum(1 for x in res if x["statut"] == s) for s in ("ok", "ecart", "indetermine")}
    summary["equilibre_N"] = next(x["statut"] for x in res if x["check"] == "B:actif=passif" and x["col"] == "montant_net_N")
    summary["equilibre_N1"] = next(x["statut"] for x in res if x["check"] == "B:actif=passif" and x["col"] == "montant_net_N1")
    return {"resume": summary, "controles": res}
