"""Output schema: one JSON object per page (actif or passif).

TP minimum: poste, rubrique, montant_net_N, montant_net_N1.
Additions (justified in the report):
  - type        : rubrique / poste / total -> lets us re-check sub-totals automatically
  - brut_N, amort_prov_N (actif only) -> enables the check NET = BRUT - AMORT
  - nature, exercice_clos, unite (page level) -> context; the unit is never guessed
Empty cells are null (never 0) so that "empty" and "zero" stay different.
Amounts are JSON numbers in the printed unit, dot as decimal separator, sign kept.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

AMOUNT_COLS = {
    "actif": ["brut_N", "amort_prov_N", "montant_net_N", "montant_net_N1"],
    "passif": ["montant_net_N", "montant_net_N1"],
}
# reference column names -> output column names
REF_TO_OUT = {"brut_N": "brut_N", "amort_prov_N": "amort_prov_N", "net_N": "montant_net_N", "net_N1": "montant_net_N1"}


class LigneActif(BaseModel):
    poste: str = Field(description="libellé exact de la ligne")
    type: Literal["rubrique", "poste", "total"]
    rubrique: Optional[str] = Field(None, description="rubrique parente (pour un poste)")
    brut_N: Optional[float] = None
    amort_prov_N: Optional[float] = None
    montant_net_N: Optional[float] = None
    montant_net_N1: Optional[float] = None


class LignePassif(BaseModel):
    poste: str
    type: Literal["rubrique", "poste", "total"]
    rubrique: Optional[str] = None
    montant_net_N: Optional[float] = None
    montant_net_N1: Optional[float] = None


class PageActif(BaseModel):
    nature: Literal["actif"]
    exercice_clos: Optional[str] = Field(None, description="date JJ/MM/AAAA")
    unite: Optional[str] = None
    lignes: list[LigneActif]


class PagePassif(BaseModel):
    nature: Literal["passif"]
    exercice_clos: Optional[str] = None
    unite: Optional[str] = None
    lignes: list[LignePassif]


PAGE_MODELS = {"actif": PageActif, "passif": PagePassif}


def json_schema(nature: str) -> dict:
    """Plain JSON schema (no $defs/$ref) usable by Ollama `format` and Gemini."""
    num = {"anyOf": [{"type": "number"}, {"type": "null"}]}
    txt = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    props = {"poste": {"type": "string"},
             "type": {"type": "string", "enum": ["rubrique", "poste", "total"]},
             "rubrique": txt}
    props.update({c: num for c in AMOUNT_COLS[nature]})
    return {
        "type": "object",
        "properties": {
            "nature": {"type": "string", "enum": [nature]},
            "exercice_clos": txt,
            "unite": txt,
            "lignes": {"type": "array", "items": {
                "type": "object", "properties": props, "required": list(props)}},
        },
        "required": ["nature", "exercice_clos", "unite", "lignes"],
    }
