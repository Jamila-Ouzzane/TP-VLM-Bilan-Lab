"""Run extraction experiments and score them.

Examples:
  python -m src.run --backend ollama --model qwen3-vl:4b-instruct --variants all --runs 3
  python -m src.run --backend ollama --model gemma3:4b --variants schema --runs 3
  python -m src.run --backend ollama --model qwen3-vl:4b-instruct --variants schema --mode strips

Each run writes outputs/runs/<model>/<mode>_<images>/<variant>/run_<k>/ with the raw answers,
bilan.json (the extracted bilan), controles.json (Part D checks), evaluation.json, meta.json,
and appends one line to outputs/results.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
from datetime import datetime, timezone

from . import backends, prompts
from .config import IMG_DIR, OUT_DIR
from .evaluate import evaluate_bilan
from .parsing import normalise, parse_json
from .validate import check_bilan

NATURES = {1: "actif", 2: "passif"}
RESULTS_CSV = OUT_DIR / "results.csv"


def page_images(doc: str, images: str, mode: str, page: int) -> list:
    if mode == "strips":
        return sorted((IMG_DIR / doc / "strips").glob(f"page_{page:02d}_strip_*.png"))
    return [IMG_DIR / doc / images / f"page_{page:02d}.png"]


def call(backend, model, prompt, img, **kw):
    if backend == "ollama":
        return backends.ollama_chat(model, prompt, img, **kw)
    if backend == "gemini":
        return backends.gemini_generate(model, prompt, img, **kw)
    raise ValueError(backend)


def run_one(backend, model, variant, k, doc, images, mode, ref, max_side, num_ctx=9216, think=None):
    slug = re.sub(r"[^A-Za-z0-9.]+", "_", model)
    cfg = (f"{mode}_{images}" + (f"_ctx{num_ctx}" if backend == "ollama" and num_ctx != 9216 else "")
           + ("_nothink" if think is False else ""))
    out = OUT_DIR / "runs" / slug / cfg / variant / f"run_{k}"
    out.mkdir(parents=True, exist_ok=True)
    pages, meta = {}, {"backend": backend, "model": model, "variant": variant, "run": k, "doc": doc,
                       "images": images, "mode": mode, "num_ctx": num_ctx if backend == "ollama" else None, "think": think, "utc": datetime.now(timezone.utc).isoformat(),
                       "calls": []}
    strict_all, schema_all = True, True
    for pno, nature in NATURES.items():
        prompt = prompts.build(variant, nature)
        merged = None
        for s, img in enumerate(page_images(doc, images, mode, pno), 1):
            tag = f"page_{pno:02d}" + (f"_strip_{s}" if mode == "strips" else "")
            try:
                kw = {"max_side": max_side, "num_ctx": num_ctx, "think": think} if backend == "ollama" else {}
                res = call(backend, model, prompt, img, **kw)
            except Exception as e:
                res = {"text": "", "error": f"{type(e).__name__}: {e}"[:300]}
            (out / f"{tag}.raw.txt").write_text(res["text"], encoding="utf-8")
            obj, strict, perr = parse_json(res["text"])
            page, schema_ok, serr = normalise(obj, nature)
            strict_all &= strict
            schema_all &= schema_ok
            meta["calls"].append({k2: v for k2, v in res.items() if k2 != "text"} |
                                 {"tag": tag, "json_strict": strict, "json_ok": obj is not None,
                                  "schema_ok": schema_ok, "parse_error": perr, "schema_error": serr,
                                  "n_lignes": len(page["lignes"]) if page else 0})
            if page:
                if merged is None:
                    merged = page
                else:  # strips repeat nothing but the header -> concatenate rows
                    merged["lignes"] += page["lignes"]
                    merged["exercice_clos"] = merged["exercice_clos"] or page["exercice_clos"]
        if merged:
            pages[nature] = merged
    bilan = {"document": doc, "modele": model, "variante": variant, "pages": pages}
    checks = check_bilan(pages.get("actif"), pages.get("passif"))
    ev = evaluate_bilan(ref, pages)
    for name, obj in (("bilan", bilan), ("controles", checks), ("evaluation", ev), ("meta", meta)):
        (out / f"{name}.json").write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    calls = meta["calls"]
    row = {
        "utc": meta["utc"][:19], "backend": backend, "model": model, "mode": mode, "images": images,
        "num_ctx": meta["num_ctx"], "variant": variant, "run": k,
        "json_strict": strict_all, "json_ok": all(c["json_ok"] for c in calls), "schema_ok": schema_all,
        "exactitude": ev["exactitude"], "cellules_ok": ev["cellules_ok"], "cellules_total": ev["cellules_total"],
        "exactitude_globale": ev["exactitude_globale"],
        "inventes": ev["inventes"], "lignes_trouvees": ev["lignes_trouvees"], "lignes_ref": ev["lignes_ref"],
        "controles_ok": checks["resume"]["ok"], "controles_ecart": checks["resume"]["ecart"],
        "controles_indet": checks["resume"]["indetermine"],
        "equilibre_N": checks["resume"]["equilibre_N"], "equilibre_N1": checks["resume"]["equilibre_N1"],
        "date_ok": all(p["date_ok"] for p in ev["pages"]),
        "latence_s": round(sum(c.get("wall_s", 0) for c in calls), 1),
        "load_s": round(sum(c.get("load_s", 0) or 0 for c in calls), 1),
        "tokens_in": sum(c.get("input_tokens") or 0 for c in calls),
        "tokens_out": sum(c.get("output_tokens") or 0 for c in calls),
        "tronque": any(c.get("done_reason") == "length" or c.get("finish_reason") == "MAX_TOKENS" for c in calls),
        "erreur": next((c["error"] for c in calls if c.get("error")), ""),
        "types_erreurs": json.dumps(ev["types_erreurs"]),
        "dir": str(out.relative_to(OUT_DIR)),
    }
    new = not RESULTS_CSV.exists()
    with RESULTS_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="ollama", choices=["ollama", "gemini"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--variants", default="all")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--doc", default="bilan_group_9")
    ap.add_argument("--images", default="masked", choices=["masked", "clean", "degraded"])
    ap.add_argument("--mode", default="page", choices=["page", "strips"])
    ap.add_argument("--max-side", type=int, default=1600)
    ap.add_argument("--num-ctx", type=int, default=9216)
    ap.add_argument("--think", default="auto", choices=["auto", "on", "off"],
                    help="Ollama thinking switch for thinking models (auto = model default)")
    ap.add_argument("--unload", action="store_true", help="unload the Ollama model at the end")
    a = ap.parse_args()
    variants = prompts.VARIANTS if a.variants == "all" else a.variants.split(",")
    ref = json.loads((OUT_DIR / "reference" / f"{a.doc}_reference.json").read_text(encoding="utf-8"))
    t0 = time.time()
    for k in range(1, a.runs + 1):          # run k of every variant, then run k+1
        for v in variants:
            think = {"auto": None, "on": True, "off": False}[a.think]
            r = run_one(a.backend, a.model, v, k, a.doc, a.images, a.mode, ref, a.max_side, a.num_ctx, think)
            print(f"[{time.time() - t0:7.0f}s] {a.model} {v:12} run {k}: acc={r['exactitude']:.3f} "
                  f"({r['cellules_ok']}/{r['cellules_total']}) strict={r['json_strict']} schema={r['schema_ok']} "
                  f"checks ok/ecart/indet={r['controles_ok']}/{r['controles_ecart']}/{r['controles_indet']} "
                  f"lat={r['latence_s']}s {r['erreur'][:80]}", flush=True)
            if a.backend == "ollama" and k == 1 and v == variants[0]:
                print("   ollama ps:", backends.ollama_ps(), flush=True)
    if a.backend == "ollama" and a.unload:
        backends.ollama_unload(a.model)


if __name__ == "__main__":
    main()
