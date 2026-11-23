# Extraction de bilans par VLM

Ce TP étudie l’extraction de montants à partir des deux pages du bilan du groupe 9. Il compare plusieurs modèles vision-langage, variantes de consignes et formats d’image, puis évalue les montants extraits à partir d’une référence.

## Consulter le travail

- [Notebook du TP](TP_VLM_Bilans.ipynb) pour suivre les étapes de l’expérience.
- [Compte rendu en PDF](Compte-rendu%20TP%20extraction%20de%20bilans%20par%20VLM.pdf) pour lire l’analyse.
- [Partie A](docs/partie_A.md) pour comprendre la structure du bilan et les contrôles comptables.
- [Tableaux de résultats](outputs/report/tables.md) et [données au format CSV](outputs/results.csv) pour comparer les essais.

## Retrouver un résultat

Dans `outputs/runs/`, chaque essai est classé par modèle, format d’image et variante de consigne. Le fichier `bilan.json` contient les données extraites, `evaluation.json` les résultats de la comparaison avec la référence, et `controles.json` les résultats des contrôles comptables.
