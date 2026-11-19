"""Build result tables (Markdown) and figures (PNG) from outputs/results.csv.

Usage: python -m src.report      -> outputs/report/{tables.md, fig_*.png}
No inference: only reads saved results.
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import OUT_DIR
from .prompts import VARIANTS

REP = OUT_DIR / "report"
REP.mkdir(parents=True, exist_ok=True)

# reference palette (light mode) - categorical slots in fixed order, blue sequential ramp
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
SEQ = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF})

ERR_GROUPS = {  # fold the evaluator's types into 5 readable groups
    "absent_ligne": "Ligne absente",
    "decalage_ligne": "Décalage de ligne",
    "chiffres": "Valeur fausse", "signe": "Valeur fausse", "decalage_col": "Valeur fausse",
    "manquant": "Montant manquant",
    "invente": "Valeur inventée", "zero_vide": "Valeur inventée",
}
ERR_ORDER = ["Ligne absente", "Décalage de ligne", "Valeur fausse", "Montant manquant", "Valeur inventée"]


def label(row):
    m = row["model"]
    if row.get("num_ctx") and row["backend"] == "ollama" and int(row["num_ctx"]) != 9216:
        m += f" (ctx {int(row['num_ctx']) // 1024}k)"
    if "_nothink" in str(row.get("dir", "")):
        m += " (think off)"
    if row["mode"] != "page" or row["images"] != "masked":
        m += f" [{row['mode']}/{row['images']}]"
    return m


def load():
    d = pd.read_csv(OUT_DIR / "results.csv")
    d["config"] = d.apply(label, axis=1)
    return d


def agg(d):
    """mean over runs per config x variant (local = 1 run, API = 3 runs)."""
    g = d.groupby(["config", "backend", "variant"])
    out = g.agg(runs=("run", "nunique"), exactitude=("exactitude", "mean"), ex_min=("exactitude", "min"),
                ex_max=("exactitude", "max"), ex_glob=("exactitude_globale", "mean"), json_strict=("json_strict", "mean"), schema_ok=("schema_ok", "mean"),
                lignes=("lignes_trouvees", "mean"), inventes=("inventes", "mean"),
                controles_ecart=("controles_ecart", "mean"), latence_s=("latence_s", "mean"),
                tokens_out=("tokens_out", "mean")).reset_index()
    return out


def fig_heatmap(a, col="exactitude", fname="fig_exactitude_heatmap.png",
                title="Exactitude des montants par modèle et technique de prompt (112 montants)"):
    piv = a.pivot(index="config", columns="variant", values=col).reindex(columns=VARIANTS)
    piv = piv.loc[piv.max(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(8.2, 0.55 * len(piv) + 1.6))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", SEQ)
    ax.imshow(piv.values, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            v = piv.values[i, j]
            if pd.notna(v):
                ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=9,
                        color="white" if v > 0.55 else INK)
    ax.set_xticks(range(len(VARIANTS)), VARIANTS)
    ax.set_yticks(range(len(piv)), piv.index)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, loc="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(REP / fname, dpi=160)
    plt.close(fig)


def best_per_config(a):
    """best variant = highest overall accuracy (penalises invented values), ties -> amounts accuracy"""
    a = a.sort_values(["ex_glob", "exactitude"], ascending=False)
    return a.groupby("config", sort=False).head(1)


def fig_errors(d, best):
    rows = []
    for _, b in best.iterrows():
        sub = d[(d.config == b.config) & (d.variant == b.variant)]
        counts = {g: 0.0 for g in ERR_ORDER}
        for _, r in sub.iterrows():
            for t, n in json.loads(r.types_erreurs).items():
                counts[ERR_GROUPS.get(t, "Valeur fausse")] += n / len(sub)
        rows.append({"config": f"{b.config} — {b.variant}", **counts})
    e = pd.DataFrame(rows).set_index("config").iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.2, 0.5 * len(e) + 1.8))
    left = pd.Series(0.0, index=e.index)
    for k, g in enumerate(ERR_ORDER):
        ax.barh(e.index, e[g], left=left, color=SERIES[k], height=0.6, label=g,
                edgecolor=SURF, linewidth=2)
        left += e[g]
    ax.set_xlabel("Nombre d'erreurs (cellules)")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.legend(ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(0, -0.18), fontsize=9)
    ax.set_title("Types d'erreurs — meilleure variante de chaque modèle", loc="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(REP / "fig_types_erreurs.png", dpi=160)
    plt.close(fig)


def fig_latency(best):
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ax.scatter(best.latence_s, best.ex_glob, s=70, color=SERIES[0], edgecolor=SURF, linewidth=2, zorder=3)
    for _, b in best.iterrows():
        ax.annotate(b.config, (b.latence_s, b.ex_glob), xytext=(6, 4), textcoords="offset points",
                    fontsize=8.5, color=INK2)
    ax.set_xlabel("Latence par bilan (2 pages, s)")
    ax.set_ylabel("Exactitude globale (meilleure variante)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylim(-0.05, 1.05)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("Compromis exactitude / latence", loc="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(REP / "fig_exactitude_latence.png", dpi=160)
    plt.close(fig)


def tables(d, a, best):
    lines = ["# Résultats (générés par `python -m src.report`)\n"]
    piv = a.pivot(index="config", columns="variant", values="exactitude").reindex(columns=VARIANTS)
    piv = piv.loc[piv.max(axis=1).sort_values(ascending=False).index]
    lines.append("## Exactitude des montants (112 cellules) par modèle × variante\n")
    lines.append("| Modèle | " + " | ".join(VARIANTS) + " |")
    lines.append("|---|" + "---|" * len(VARIANTS))
    for cfg, r in piv.iterrows():
        lines.append(f"| {cfg} | " + " | ".join("—" if pd.isna(v) else f"{v:.1%}" for v in r) + " |")
    lines.append("\n## Détail par modèle × variante\n")
    lines.append("| Modèle | Variante | Runs | Exactitude montants (min–max) | Exactitude globale /278 | JSON strict | Schéma OK | Lignes /90 | "
                 "Inventées | Contrôles en écart | Latence (s) | Tokens sortie |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for _, r in a.sort_values(["config", "variant"]).iterrows():
        rng = f"{r.exactitude:.1%}" + (f" ({r.ex_min:.1%}–{r.ex_max:.1%})" if r.runs > 1 else "")
        lines.append(f"| {r.config} | {r.variant} | {r.runs} | {rng} | {r.ex_glob:.1%} | {r.json_strict:.0%} | {r.schema_ok:.0%} | "
                     f"{r.lignes:.0f} | {r.inventes:.0f} | {r.controles_ecart:.0f} | {r.latence_s:.0f} | {r.tokens_out:.0f} |")
    lines.append("\n## Meilleure variante par modèle\n")
    lines.append("| Modèle | Variante | Exactitude montants | Exactitude globale | Latence (s) |")
    lines.append("|---|---|---|---|---|")
    for _, b in best.iterrows():
        lines.append(f"| {b.config} | {b.variant} | {b.exactitude:.1%} | {b.ex_glob:.1%} | {b.latence_s:.0f} |")
    pipe = sorted((OUT_DIR / "bilans").glob("*.json")) if (OUT_DIR / "bilans").exists() else []
    if pipe:
        lines.append("\n## Pipeline Tier-3 : auto-correction guidée par les contrôles comptables\n")
        lines.append("| Modèle | Variante | Images | Contexte correction | Exact. montants avant → après | "
                     "Exact. globale avant → après | Contrôles en écart avant → après | Corrections acceptées | "
                     "Latence totale (s) | À relire |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for p in pipe:
            b = json.loads(p.read_text(encoding="utf-8"))
            ev, ex = b.get("evaluation_reference"), b["extraction"]
            if not ev:
                continue
            av, ap = ev["avant_correction"], ev["apres_correction"]
            journal = ex["journal"]
            corr = [j for j in journal if j["round"] > 0]
            ctx = "—" if ex["backend"] != "ollama" else f"{(ex.get('ctx_correction') or 9216) // 1024}k"
            lines.append(f"| {ex['modele']} | {ex['variante']} | {ex['images']} | {ctx} | "
                         f"{av['exactitude']:.1%} → {ap['exactitude']:.1%} | "
                         f"{av['exactitude_globale']:.1%} → {ap['exactitude_globale']:.1%} | "
                         f"{av['controles']['ecart']} → {ap['controles']['ecart']} | "
                         + (f"{sum(1 for j in corr if j['accepte'])}/{len(corr)}" if all("accepte" in j for j in corr)
                            else f"n/d ({len(corr)} appels)") + " | "
                         f"{sum(j.get('wall_s') or 0 for j in journal):.0f} | {'oui' if b['a_relire'] else 'non'} |")
    (REP / "tables.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    d = load()
    a = agg(d)
    best = best_per_config(a)
    fig_heatmap(a)
    fig_heatmap(a, "ex_glob", "fig_exactitude_globale_heatmap.png",
                "Exactitude globale (278 cellules, cases vides comprises) par modèle et prompt")
    fig_errors(d, best)
    fig_latency(best)
    tables(d, a, best)
    print(best[["config", "variant", "exactitude", "ex_glob", "latence_s"]].to_string(index=False))
    print("->", REP)


if __name__ == "__main__":
    main()
