"""Parse a model answer into a normalised page dict.

Two parse levels are recorded separately:
  strict  : json.loads(raw) must succeed as-is (what a production pipeline needs)
  lenient : strip ```json fences / surrounding text, take the outermost {...}
The evaluation uses the lenient parse, so that a fence does not hide the reading quality;
the strict rate is reported to show the formatting problem itself.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from .schema import AMOUNT_COLS, PAGE_MODELS


def parse_json(raw: str) -> tuple[dict | None, bool, str | None]:
    """-> (obj, strict_ok, error)"""
    try:
        return json.loads(raw), True, None
    except Exception:
        pass
    txt = re.sub(r"^\s*```(?:json)?|```\s*$", "", raw.strip(), flags=re.M)
    a, b = txt.find("{"), txt.rfind("}")
    if a < 0 or b <= a:
        return None, False, "no JSON object found"
    try:
        return json.loads(txt[a:b + 1]), False, None
    except Exception as e:
        return None, False, f"invalid JSON: {e}"[:200]


def to_amount(v) -> str | None:
    """Any model value -> canonical Decimal string with 2 decimals, or None."""
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return str(Decimal(repr(v)).quantize(Decimal("0.01")))
    s = str(v).strip().replace(" ", " ").replace("\xa0", " ")
    if s.lower() in ("", "null", "none", "na", "n/a", "-", "?"):
        return None
    s = s.replace(" ", "")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:  # 1.234,56 or 1,234.56
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    try:
        return str(Decimal(s).quantize(Decimal("0.01")))
    except InvalidOperation:
        return None


def infer_type(label: str) -> str:
    l = label.strip()
    if l.upper().startswith("TOTAL"):
        return "total"
    if l.startswith("*"):
        return "poste"
    letters = [c for c in l if c.isalpha()]
    return "rubrique" if letters and sum(c.isupper() for c in letters) / len(letters) > 0.8 else "poste"


def normalise(obj: dict | None, nature: str) -> tuple[dict | None, bool, str | None]:
    """-> (page, schema_ok, schema_error). Page has canonical amounts (str) and types."""
    if not isinstance(obj, dict):
        return None, False, "not an object"
    schema_ok, err = True, None
    try:
        PAGE_MODELS[nature].model_validate(obj)
    except ValidationError as e:
        schema_ok, err = False, str(e).splitlines()[0][:200]
    # lenient: unwrap {"actif": {...}} / {"bilan": {...}} style wrappers (schema_ok stays False)
    if "lignes" not in obj:
        inner = [v for v in obj.values() if isinstance(v, dict) and "lignes" in v]
        if len(inner) == 1:
            obj = inner[0]
    rows = obj.get("lignes") or obj.get("lines") or obj.get("rows") or []
    if isinstance(rows, dict):
        rows = list(rows.values())
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        label = str(r.get("poste") or r.get("libelle") or r.get("label") or "").strip()
        typ = r.get("type") if r.get("type") in ("rubrique", "poste", "total") else infer_type(label)
        row = {"poste": label.lstrip("* ").strip(), "type": typ, "rubrique": r.get("rubrique")}
        for c in AMOUNT_COLS[nature]:
            row[c] = to_amount(r.get(c))
        out.append(row)
    page = {"nature": nature, "exercice_clos": obj.get("exercice_clos"), "unite": obj.get("unite"), "lignes": out}
    return page, schema_ok, err
