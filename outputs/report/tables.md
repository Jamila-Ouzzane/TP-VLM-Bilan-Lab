# Résultats (générés par `python -m src.report`)

## Exactitude des montants (112 cellules) par modèle × variante

| Modèle | baseline | role | constraints | fewshot | json_mode | schema |
|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| qwen3-vl:4b-instruct [strips/masked] | — | — | 96.4% | — | — | 98.2% |
| qwen2.5vl:7b | 91.1% | 92.9% | 87.5% | 96.4% | 96.4% | 96.4% |
| qwen3-vl:4b-instruct [page/degraded] | — | — | 85.7% | — | — | 87.5% |
| qwen3-vl:4b-instruct | 18.8% | 18.8% | 78.6% | 78.6% | 80.4% | 80.4% |
| minicpm-v:8b | 25.0% | 46.4% | 0.0% | 14.3% | 11.6% | 9.8% |
| gemma3:4b | 0.0% | 3.6% | 27.7% | 19.6% | 14.3% | 22.3% |
| granite3.2-vision:2b | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| granite3.2-vision:2b (ctx 16k) | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| qwen3-vl:8b | — | — | 0.0% | — | — | — |
| qwen3-vl:8b (think off) | — | — | 0.0% | — | — | 0.0% |

## Détail par modèle × variante

| Modèle | Variante | Runs | Exactitude montants (min–max) | Exactitude globale /278 | JSON strict | Schéma OK | Lignes /90 | Inventées | Contrôles en écart | Latence (s) | Tokens sortie |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | baseline | 3 | 100.0% (100.0%–100.0%) | 41.7% | 0% | 100% | 46 | 0 | 0 | 29 | 4020 |
| gemini-3.1-flash-lite | constraints | 3 | 100.0% (100.0%–100.0%) | 100.0% | 100% | 100% | 90 | 0 | 0 | 37 | 8021 |
| gemini-3.1-flash-lite | fewshot | 3 | 100.0% (100.0%–100.0%) | 100.0% | 100% | 100% | 90 | 0 | 0 | 54 | 7994 |
| gemini-3.1-flash-lite | json_mode | 3 | 100.0% (100.0%–100.0%) | 100.0% | 100% | 100% | 90 | 0 | 0 | 36 | 7462 |
| gemini-3.1-flash-lite | role | 3 | 100.0% (100.0%–100.0%) | 54.0% | 0% | 100% | 63 | 0 | 0 | 38 | 4954 |
| gemini-3.1-flash-lite | schema | 3 | 100.0% (100.0%–100.0%) | 100.0% | 100% | 100% | 90 | 0 | 0 | 36 | 7148 |
| gemma3:4b | baseline | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 190 | 2748 |
| gemma3:4b | constraints | 1 | 27.7% | 18.4% | 0% | 0% | 38 | 36 | 14 | 132 | 3805 |
| gemma3:4b | fewshot | 1 | 19.6% | 34.2% | 0% | 100% | 52 | 19 | 32 | 154 | 4914 |
| gemma3:4b | json_mode | 1 | 14.3% | 20.1% | 100% | 100% | 45 | 35 | 43 | 83 | 4110 |
| gemma3:4b | role | 1 | 3.6% | 1.4% | 0% | 0% | 15 | 8 | 2 | 99 | 2258 |
| gemma3:4b | schema | 1 | 22.3% | 37.0% | 100% | 100% | 55 | 27 | 41 | 97 | 4714 |
| granite3.2-vision:2b | baseline | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 33 | 239 |
| granite3.2-vision:2b | constraints | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 33 | 1479 |
| granite3.2-vision:2b | fewshot | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 21 | 718 |
| granite3.2-vision:2b | json_mode | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 11 | 535 |
| granite3.2-vision:2b | role | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 10 | 126 |
| granite3.2-vision:2b | schema | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 12 | 122 |
| granite3.2-vision:2b (ctx 16k) | baseline | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 19 | 239 |
| granite3.2-vision:2b (ctx 16k) | constraints | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 114 | 5832 |
| granite3.2-vision:2b (ctx 16k) | fewshot | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 223 | 11264 |
| granite3.2-vision:2b (ctx 16k) | json_mode | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 113 | 5826 |
| granite3.2-vision:2b (ctx 16k) | role | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 10 | 126 |
| granite3.2-vision:2b (ctx 16k) | schema | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 227 | 11264 |
| minicpm-v:8b | baseline | 1 | 25.0% | 10.1% | 0% | 0% | 33 | 84 | 30 | 436 | 5861 |
| minicpm-v:8b | constraints | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 776 | 11264 |
| minicpm-v:8b | fewshot | 1 | 14.3% | 9.3% | 0% | 0% | 34 | 20 | 12 | 571 | 7916 |
| minicpm-v:8b | json_mode | 1 | 11.6% | 7.5% | 0% | 0% | 30 | 20 | 20 | 554 | 7804 |
| minicpm-v:8b | role | 1 | 46.4% | 18.7% | 100% | 0% | 67 | 106 | 35 | 439 | 6437 |
| minicpm-v:8b | schema | 1 | 9.8% | 6.1% | 0% | 0% | 33 | 26 | 18 | 559 | 8032 |
| qwen2.5vl:7b | baseline | 1 | 91.1% | 36.7% | 0% | 100% | 90 | 26 | 25 | 770 | 7397 |
| qwen2.5vl:7b | constraints | 1 | 87.5% | 90.6% | 0% | 0% | 90 | 12 | 22 | 673 | 7026 |
| qwen2.5vl:7b | fewshot | 1 | 96.4% | 88.5% | 0% | 100% | 89 | 26 | 24 | 696 | 7336 |
| qwen2.5vl:7b | json_mode | 1 | 96.4% | 88.5% | 100% | 100% | 89 | 26 | 24 | 700 | 7328 |
| qwen2.5vl:7b | role | 1 | 92.9% | 37.4% | 0% | 100% | 90 | 26 | 25 | 728 | 7292 |
| qwen2.5vl:7b | schema | 1 | 96.4% | 89.2% | 100% | 100% | 90 | 26 | 24 | 706 | 7387 |
| qwen3-vl:4b-instruct | baseline | 2 | 18.8% (18.8%–18.8%) | 7.5% | 100% | 100% | 64 | 6 | 13 | 190 | 6697 |
| qwen3-vl:4b-instruct | constraints | 1 | 78.6% | 86.0% | 100% | 100% | 90 | 15 | 4 | 209 | 7227 |
| qwen3-vl:4b-instruct | fewshot | 1 | 78.6% | 84.5% | 100% | 100% | 89 | 15 | 4 | 204 | 7149 |
| qwen3-vl:4b-instruct | json_mode | 1 | 80.4% | 85.2% | 100% | 100% | 89 | 15 | 2 | 204 | 7151 |
| qwen3-vl:4b-instruct | role | 1 | 18.8% | 7.5% | 100% | 100% | 64 | 11 | 19 | 183 | 6755 |
| qwen3-vl:4b-instruct | schema | 1 | 80.4% | 84.5% | 100% | 100% | 89 | 17 | 4 | 209 | 7165 |
| qwen3-vl:4b-instruct [page/degraded] | constraints | 1 | 85.7% | 85.6% | 100% | 100% | 90 | 16 | 7 | 201 | 7278 |
| qwen3-vl:4b-instruct [page/degraded] | schema | 1 | 87.5% | 88.8% | 100% | 100% | 89 | 13 | 4 | 204 | 7161 |
| qwen3-vl:4b-instruct [strips/masked] | constraints | 1 | 96.4% | 96.0% | 100% | 100% | 90 | 7 | 3 | 208 | 7195 |
| qwen3-vl:4b-instruct [strips/masked] | schema | 1 | 98.2% | 96.8% | 100% | 100% | 90 | 7 | 5 | 204 | 7437 |
| qwen3-vl:8b | constraints | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 1337 | 11264 |
| qwen3-vl:8b (think off) | constraints | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 1329 | 11264 |
| qwen3-vl:8b (think off) | schema | 1 | 0.0% | 0.0% | 0% | 0% | 0 | 0 | 0 | 1355 | 11264 |

## Meilleure variante par modèle

| Modèle | Variante | Exactitude montants | Exactitude globale | Latence (s) |
|---|---|---|---|---|
| gemini-3.1-flash-lite | constraints | 100.0% | 100.0% | 37 |
| qwen3-vl:4b-instruct [strips/masked] | schema | 98.2% | 96.8% | 204 |
| qwen2.5vl:7b | constraints | 87.5% | 90.6% | 673 |
| qwen3-vl:4b-instruct [page/degraded] | schema | 87.5% | 88.8% | 204 |
| qwen3-vl:4b-instruct | constraints | 78.6% | 86.0% | 209 |
| gemma3:4b | schema | 22.3% | 37.0% | 97 |
| minicpm-v:8b | role | 46.4% | 18.7% | 439 |
| granite3.2-vision:2b | baseline | 0.0% | 0.0% | 33 |
| granite3.2-vision:2b (ctx 16k) | baseline | 0.0% | 0.0% | 19 |
| qwen3-vl:8b | constraints | 0.0% | 0.0% | 1337 |
| qwen3-vl:8b (think off) | constraints | 0.0% | 0.0% | 1329 |

## Pipeline Tier-3 : auto-correction guidée par les contrôles comptables

| Modèle | Variante | Images | Contexte correction | Exact. montants avant → après | Exact. globale avant → après | Contrôles en écart avant → après | Corrections acceptées | Latence totale (s) | À relire |
|---|---|---|---|---|---|---|---|---|---|
| gemini-3.1-flash-lite | constraints | masked | — | 100.0% → 100.0% | 100.0% → 100.0% | 0 → 0 | 0/0 | 33 | non |
| qwen3-vl:4b-instruct | constraints | degraded | 9k | 85.7% → 85.7% | 85.6% → 85.6% | 7 → 7 | n/d (2 appels) | 371 | oui |
| qwen3-vl:4b-instruct | constraints | masked | 12k | 78.6% → 78.6% | 86.0% → 86.0% | 4 → 4 | 2/2 | 466 | oui |
| qwen3-vl:4b-instruct | constraints | masked | 9k | 78.6% → 78.6% | 86.0% → 86.0% | 4 → 4 | n/d (2 appels) | 376 | oui |
