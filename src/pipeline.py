"""End-to-end pipeline (Tier-3): PDF(s) -> one validated JSON per bilan.

  preprocess (render + mask + clean)  ->  VLM extraction per page (chosen backend/variant)
  ->  accounting checks  ->  if a check fails: ONE self-correction round where the model gets
      the image again, its own JSON and the list of failed checks  ->  outputs/bilans/<doc>.json

Batch: --pdf accepts a file or a folder.

  python -m src.pipeline --pdf data/pdf --backend ollama --model qwen3-vl:4b-instruct --variant schema
  python -m src.pipeline --pdf data/pdf/bilan_group_9.pdf --backend gemini --variant schema
"""
from __future__ import annotations

import argparse
import json
import time
from decimal import Decimal
from pathlib import Path

from . import prompts
from .config import GEMINI_MODEL, IMG_DIR, OUT_DIR
from .evaluate import evaluate_bilan
from .parsing import normalise, parse_json
from .preprocess import process
from .run import call
from .validate import check_bilan

NATURES = {1: "actif", 2: "passif"}


def correction_prompt(base: dict, page: dict, failed: list[dict]) -> dict:
    lst = "\n".join(f"- {c['check'][2:]} / {c['col']} : imprimé {c['attendu']}, somme recalculée {c['calcule']}"
                    for c in failed[:15])
    user = (base["user"] + "\n\nTa première transcription est ci-dessous. Les contrôles comptables suivants "
            "ÉCHOUENT (somme des postes ≠ rubrique, total ≠ somme, ou NET ≠ BRUT − AMORT) :\n" + lst +
            "\n\nRelis attentivement l'image pour ces lignes (montant sur la mauvaise ligne ? chiffre oublié ? "
            "case vide remplie ?). Corrige uniquement ce qui est faux d'après l'image ; ne modifie jamais un "
            "montant pour forcer l'égalité. Renvoie le JSON complet corrigé.\n\nPremière transcription :\n"
            + json.dumps(page, ensure_ascii=False))
    return {**base, "user": user}


def to_number(page: dict) -> dict:
    out = json.loads(json.dumps(page))
    for r in out["lignes"]:
        for k, v in r.items():
            if k not in ("poste", "type", "rubrique") and v is not None:
                r[k] = float(Decimal(v))
    return out


def extract_bilan(pdf: Path, backend: str, model: str, variant: str, images: str, max_rounds: int = 1,
                  correction_ctx: int = 12288) -> dict:
    process(pdf)  # render + mask + clean + strips + degraded
    doc = pdf.stem
    pages, log = {}, []
    for pno, nature in NATURES.items():
        img = IMG_DIR / doc / images / f"page_{pno:02d}.png"
        prompt = prompts.build(variant, nature)
        res = call(backend, model, prompt, img)
        obj, strict, _ = parse_json(res["text"])
        page, schema_ok, _ = normalise(obj, nature)
        log.append({"page": nature, "round": 0, "wall_s": res.get("wall_s"), "json_strict": strict,
                    "schema_ok": schema_ok, "input_tokens": res.get("input_tokens"),
                    "output_tokens": res.get("output_tokens"), "stop": res.get("done_reason") or res.get("finish_reason")})
        pages[nature] = page or {"nature": nature, "exercice_clos": None, "unite": None, "lignes": []}
    checks = check_bilan(pages["actif"], pages["passif"])
    pages0, checks0 = json.loads(json.dumps(pages)), checks  # kept to measure the correction gain
    for rnd in range(1, max_rounds + 1):
        if checks["resume"]["ecart"] == 0:
            break
        for nature in ("actif", "passif"):
            failed = [c for c in checks["controles"] if c["page"] == nature and c["statut"] == "ecart"]
            if not failed:
                continue
            pno = 1 if nature == "actif" else 2
            img = IMG_DIR / doc / images / f"page_{pno:02d}.png"
            # the correction prompt carries the first JSON (~3k tokens): give it a bigger context window
            kw = {"num_ctx": correction_ctx} if backend == "ollama" else {}
            res = call(backend, model, correction_prompt(prompts.build(variant, nature), pages[nature], failed), img, **kw)
            obj, strict, _ = parse_json(res["text"])
            page, schema_ok, _ = normalise(obj, nature)
            entry = {"page": nature, "round": rnd, "wall_s": res.get("wall_s"), "failed_in": len(failed),
                     "json_strict": strict, "schema_ok": schema_ok, "input_tokens": res.get("input_tokens"),
                     "output_tokens": res.get("output_tokens"),
                     "stop": res.get("done_reason") or res.get("finish_reason"), "accepte": False}
            if page and page["lignes"]:
                trial = dict(pages, **{nature: page})
                new = check_bilan(trial["actif"], trial["passif"])
                entry["failed_out"] = sum(1 for c in new["controles"] if c["page"] == nature and c["statut"] == "ecart")
                if new["resume"]["ecart"] <= checks["resume"]["ecart"]:  # keep only if not worse
                    pages, checks = trial, new
                    entry["accepte"] = True
            log.append(entry)
    warnings = []
    if checks["resume"]["ecart"]:
        warnings.append(f"{checks['resume']['ecart']} contrôle(s) comptable(s) en écart : relecture humaine requise")
    if checks["resume"]["equilibre_N"] != "ok":
        warnings.append("Actif ≠ Passif (exercice N)")
    # evaluation against the hand-made reference, when one exists (not needed in production)
    ref_path = OUT_DIR / "reference" / f"{doc}_reference.json"
    evaluation = None
    if ref_path.exists():
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        keys = ("exactitude", "cellules_ok", "cellules_total", "exactitude_globale", "inventes", "types_erreurs")
        evaluation = {name: {k: ev[k] for k in keys} | {"controles": chk["resume"]}
                      for name, ev, chk in (("avant_correction", evaluate_bilan(ref, pages0), checks0),
                                            ("apres_correction", evaluate_bilan(ref, pages), checks))}
    return {
        "document": doc,
        "exercice_clos": pages["actif"].get("exercice_clos") or pages["passif"].get("exercice_clos"),
        "unite": pages["actif"].get("unite") or pages["passif"].get("unite"),
        "extraction": {"backend": backend, "modele": model, "variante": variant, "images": images,
                       "ctx_correction": correction_ctx if backend == "ollama" else None, "journal": log},
        "actif": to_number(pages["actif"])["lignes"],
        "passif": to_number(pages["passif"])["lignes"],
        "controles": checks["resume"],
        "controles_en_ecart": [c for c in checks["controles"] if c["statut"] == "ecart"],
        "avertissements": warnings,
        "a_relire": bool(warnings),
        "evaluation_reference": evaluation,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True, help="a PDF file or a folder of PDFs")
    ap.add_argument("--backend", default="ollama", choices=["ollama", "gemini"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--variant", default="schema")
    ap.add_argument("--images", default="masked", choices=["masked", "clean", "degraded"])
    ap.add_argument("--rounds", type=int, default=1, help="self-correction rounds (0 = off)")
    ap.add_argument("--correction-ctx", type=int, default=12288, help="Ollama num_ctx for correction calls")
    a = ap.parse_args()
    model = a.model or (GEMINI_MODEL if a.backend == "gemini" else "qwen3-vl:4b-instruct")
    src = Path(a.pdf)
    pdfs = sorted(src.glob("*.pdf")) if src.is_dir() else [src]
    out = OUT_DIR / "bilans"
    out.mkdir(parents=True, exist_ok=True)
    for pdf in pdfs:
        t0 = time.time()
        b = extract_bilan(pdf, a.backend, model, a.variant, a.images, a.rounds, a.correction_ctx)
        ctx = f"__ctx{a.correction_ctx // 1024}k" if a.backend == "ollama" else ""
        name = f"{pdf.stem}__{model.replace(':', '_').replace('/', '_')}__{a.images}{ctx}.json"
        (out / name).write_text(json.dumps(b, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{pdf.name}: {time.time() - t0:.0f}s  controles={b['controles']}  a_relire={b['a_relire']} -> {name}")
        if b["evaluation_reference"]:
            for k, e in b["evaluation_reference"].items():
                print(f"   {k:17} montants={e['exactitude']:.3f} globale={e['exactitude_globale']:.3f} "
                      f"ecarts={e['controles']['ecart']}", flush=True)


if __name__ == "__main__":
    main()
