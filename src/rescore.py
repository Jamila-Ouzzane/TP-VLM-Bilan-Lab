"""Re-score every saved run from its raw answers (no inference) and rebuild outputs/results.csv.

Use after changing the parser, the checks or the evaluator:  python -m src.rescore
Latencies/tokens are taken from each run's meta.json.
"""
from __future__ import annotations

import csv
import json

from .config import OUT_DIR
from .evaluate import evaluate_bilan
from .parsing import normalise, parse_json
from .validate import check_bilan

NATURE = {"page_01": "actif", "page_02": "passif"}


def rescore_run(d, refs):
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    ref = refs.setdefault(meta["doc"], json.loads(
        (OUT_DIR / "reference" / f"{meta['doc']}_reference.json").read_text(encoding="utf-8")))
    pages, strict_all, schema_all, json_all = {}, True, True, True
    for c in meta["calls"]:
        nature = NATURE[c["tag"][:7]]
        raw = (d / f"{c['tag']}.raw.txt").read_text(encoding="utf-8")
        obj, strict, perr = parse_json(raw)
        page, schema_ok, serr = normalise(obj, nature)
        c.update(json_strict=strict, json_ok=obj is not None, schema_ok=schema_ok,
                 parse_error=perr, schema_error=serr, n_lignes=len(page["lignes"]) if page else 0)
        strict_all &= strict
        schema_all &= schema_ok
        json_all &= obj is not None
        if page:
            if nature in pages:
                pages[nature]["lignes"] += page["lignes"]
            else:
                pages[nature] = page
    checks = check_bilan(pages.get("actif"), pages.get("passif"))
    ev = evaluate_bilan(ref, pages)
    bilan = {"document": meta["doc"], "modele": meta["model"], "variante": meta["variant"], "pages": pages}
    for name, obj in (("bilan", bilan), ("controles", checks), ("evaluation", ev), ("meta", meta)):
        (d / f"{name}.json").write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    calls = meta["calls"]
    return {
        "utc": meta["utc"][:19], "backend": meta["backend"], "model": meta["model"], "mode": meta["mode"],
        "images": meta["images"], "num_ctx": meta.get("num_ctx", 9216 if meta["backend"] == "ollama" else None), "variant": meta["variant"], "run": meta["run"],
        "json_strict": strict_all, "json_ok": json_all, "schema_ok": schema_all,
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
        "dir": str(d.relative_to(OUT_DIR)),
    }


def main():
    refs, rows = {}, []
    for meta in sorted((OUT_DIR / "runs").rglob("meta.json")):
        rows.append(rescore_run(meta.parent, refs))
    rows.sort(key=lambda r: r["utc"])
    with (OUT_DIR / "results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"rescored {len(rows)} runs -> outputs/results.csv")


if __name__ == "__main__":
    main()
