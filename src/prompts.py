"""The 6 prompt variants (cumulative ablation).

  baseline    : short instruction + field list
  role        : + system role (expert-comptable marocain)
  constraints : + explicit rules (null, no invention, sign, number format, all rows, order)
  fewshot     : + a worked example (fictitious company, text only)
  json_mode   : fewshot prompt + engine JSON mode (syntactically valid JSON forced)
  schema      : fewshot prompt + constrained decoding with the full JSON schema

The requested fields are identical in every variant: only the technique changes.
"""
from __future__ import annotations

import json

from .schema import AMOUNT_COLS, json_schema

VARIANTS = ["baseline", "role", "constraints", "fewshot", "json_mode", "schema"]

COLS_TXT = {
    "actif": "brut_N (BRUT), amort_prov_N (AMORT & PROVIS.), montant_net_N (NET exercice), "
             "montant_net_N1 (NET exercice précédent)",
    "passif": "montant_net_N (EXERCICE), montant_net_N1 (EXERCICE PREC.)",
}

ROLE = ("Tu es un expert-comptable marocain spécialisé dans les états de synthèse du CGNC "
        "(bilan modèle normal). Tu transcris des bilans scannés en données structurées, avec une "
        "exactitude au centime près, sans jamais inventer ni corriger un montant.")

CONSTRAINTS = """Règles impératives :
1. Transcris TOUTES les lignes du tableau, de haut en bas, dans l'ordre, y compris les lignes sans montant.
2. Une cellule vide -> null. N'écris jamais 0 pour une cellule vide. N'invente aucune valeur.
3. Ne recopie jamais un montant d'une ligne voisine ou d'une autre colonne : chaque montant reste sur sa ligne et dans sa colonne.
4. Format des nombres : le document utilise l'espace comme séparateur de milliers et la virgule décimale ("3 362 600,45").
   Écris un nombre JSON avec un point décimal (3362600.45). Recopie TOUS les chiffres. Conserve le signe "-".
5. type = "rubrique" pour les lignes en MAJUSCULES/gras (avec (A), (B)... ou TRESORERIE), "poste" pour les lignes commençant par "*", "total" pour les lignes TOTAL.
6. rubrique = libellé de la rubrique parente pour un poste ; null pour une rubrique ou un total.
7. poste = libellé tel qu'imprimé (sans l'astérisque et sans la lettre entre parenthèses).
8. exercice_clos = la date complète imprimée après "EXERCICE CLOS LE" (format JJ/MM/AAAA).
9. unite = l'unité monétaire si elle est imprimée, sinon null. Ne convertis aucun montant.
10. Réponds uniquement avec l'objet JSON, sans texte ni balises Markdown."""

FEWSHOT = """Exemple (société fictive, extrait d'un bilan actif) :
Lignes du tableau :
  IMMOBILISATIONS INCORPORELLES (B) | 120 500,00 | 40 100,00 | 80 400,00 | 95 000,00
  * Immobilisations en recherche et développement |  |  |  |
  * Brevets, marques, droits et valeurs similaires | 120 500,00 | 40 100,00 | 80 400,00 | 95 000,00
  * Matériel de transport | 551 457,34 | 551 457,34 |  |
  TOTAL I | 1 204 017,10 | 300 000,00 | 904 017,10 | 880 000,00
JSON attendu (extrait) :
{"nature": "actif", "exercice_clos": "31/12/2023", "unite": null, "lignes": [
 {"poste": "IMMOBILISATIONS INCORPORELLES", "type": "rubrique", "rubrique": null, "brut_N": 120500.00, "amort_prov_N": 40100.00, "montant_net_N": 80400.00, "montant_net_N1": 95000.00},
 {"poste": "Immobilisations en recherche et développement", "type": "poste", "rubrique": "IMMOBILISATIONS INCORPORELLES", "brut_N": null, "amort_prov_N": null, "montant_net_N": null, "montant_net_N1": null},
 {"poste": "Brevets, marques, droits et valeurs similaires", "type": "poste", "rubrique": "IMMOBILISATIONS INCORPORELLES", "brut_N": 120500.00, "amort_prov_N": 40100.00, "montant_net_N": 80400.00, "montant_net_N1": 95000.00},
 {"poste": "Matériel de transport", "type": "poste", "rubrique": "IMMOBILISATIONS CORPORELLES", "brut_N": 551457.34, "amort_prov_N": 551457.34, "montant_net_N": null, "montant_net_N1": null},
 {"poste": "TOTAL I", "type": "total", "rubrique": null, "brut_N": 1204017.10, "amort_prov_N": 300000.00, "montant_net_N": 904017.10, "montant_net_N1": 880000.00}]}
Au passif, il n'y a que deux colonnes : montant_net_N (EXERCICE) et montant_net_N1 (EXERCICE PREC.), par ex.
 {"poste": "Report à nouveau", "type": "poste", "rubrique": "CAPITAUX PROPRES", "montant_net_N": -20500.10, "montant_net_N1": null}"""


def build(variant: str, nature: str) -> dict:
    """Return {"system": str|None, "user": str, "format": None|"json"|schema}."""
    fields = (f"Champs de chaque ligne : poste, type (rubrique/poste/total), rubrique, "
              f"{', '.join(AMOUNT_COLS[nature])}.")
    head = (f"Cette image est la page {nature.upper()} d'un bilan marocain. "
            f"Extrais le tableau en JSON : un objet avec nature (\"{nature}\"), exercice_clos, unite, "
            f"et lignes (liste). {fields}\nColonnes de montants : {COLS_TXT[nature]}.")
    system, fmt, parts = None, None, [head]
    if variant != "baseline":
        system = ROLE
    if variant in ("constraints", "fewshot", "json_mode", "schema"):
        parts.append(CONSTRAINTS)
    if variant in ("fewshot", "json_mode", "schema"):
        parts.append(FEWSHOT)
    if variant == "json_mode":
        fmt = "json"
    if variant == "schema":
        fmt = json_schema(nature)
        parts.append("Schéma JSON à respecter :\n" + json.dumps(json_schema(nature), ensure_ascii=False))
    return {"system": system, "user": "\n\n".join(parts), "format": fmt}
