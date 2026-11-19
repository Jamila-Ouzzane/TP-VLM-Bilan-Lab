# Partie A — Comprendre le document

Document : `data/pdf/bilan_group_9.pdf` — 2 pages A4, « BILAN (MODELE NORMAL) », Tableau n° 1,
exercice clos le **31/12/2024**. Page 1 = ACTIF, page 2 = PASSIF.

## 1. Structure du bilan (CGNC, modèle normal)

### Actif (page 1) — 4 colonnes de montants
| Colonne | Signification |
|---|---|
| BRUT (exercice N) | valeur d'origine |
| AMORT & PROVIS. (N) | amortissements et provisions cumulés |
| NET (N) | Brut − Amort. |
| NET (exercice précédent, N-1) | net de l'année précédente |

| Masse | Rubriques | Total |
|---|---|---|
| A.I. Actif immobilisé | (A) Non-valeurs, (B) Incorporelles, (C) Corporelles, (D) Financières, (E) Écart de conversion-actif | TOTAL I |
| A.C. Actif circulant (hors trésorerie) | (F) Stocks, (G) Créances, (H) Titres et valeurs de placement, (I) Écarts de conversion-actif | TOTAL II |
| T. Trésorerie-actif | chèques, banques, caisses | TOTAL III |
| | | **TOTAL I+II+III** |

### Passif (page 2) — 2 colonnes de montants
`EXERCICE` (N) et `EXERCICE PREC.` (N-1) — pas de Brut/Amort au passif.

| Masse | Rubriques | Total |
|---|---|---|
| F.P. Financement permanent | (A) Capitaux propres, (B) Capitaux propres assimilés, (C) Dettes de financement, (D) Provisions durables, (E) Écart de conversion-passif | TOTAL I (A+B+C+D+E) |
| P.C. Passif circulant (hors trésorerie) | (F) Dettes du passif circulant, (G) Autres provisions, (H) Écarts de conversion-passif | TOTAL II (F+G+H) |
| T. Trésorerie-passif | crédits d'escompte, crédits de trésorerie, banques créditrices | TOTAL III |
| | | **TOTAL I+II+III** |

### Identités comptables vérifiables
- Σ postes d'une rubrique = montant de la rubrique (chaque colonne).
- Σ rubriques d'une masse = TOTAL I / II / III ; TOTAL I+II+III = I + II + III.
- Actif : NET = BRUT − AMORT pour chaque ligne.
- **Total actif NET (N) = Total passif (N)** et idem pour N-1 :
  20 702 296,47 = 20 702 296,47 (N) ; 21 253 217,96 = 21 253 217,96 (N-1). ✅

Contenu : 49 lignes à l'actif (68 cellules remplies), 41 au passif (44 cellules remplies),
soit **112 montants** à extraire ; 46 lignes sur 90 sont entièrement **vides**.

## 2. Pièges identifiés

| Piège | Où, dans ce bilan | Risque pour un VLM |
|---|---|---|
| **Anonymisation seulement visuelle** | Les pavés noirs sont dessinés par-dessus une couche texte qui contient toujours la raison sociale et l'identifiant fiscal (Article IS). | Fuite de données si l'on envoie le PDF (ou son texte) à une API. |
| **Postes vides** | 46 lignes sur 90 (51 %) n'ont aucun montant (Terrains, Stocks, Immobilisations financières…). | Le modèle invente une valeur ou décale les montants vers la ligne vide (**décalage de ligne**). |
| **Colonnes partiellement vides** | Ex. « Matériel de transport » : Brut et Amort remplis, Net vide ; créances : Amort vide. | Le modèle recopie le Brut dans le Net, ou décale d'une colonne. |
| **Format numérique français** | Espace comme séparateur de milliers, virgule décimale : `3 362 600,45`. | Chiffres perdus ou fusionnés (`336 200,45`), confusion virgule/point. |
| **Montants négatifs** | `Report à nouveau : -20 171,22`. | Signe « - » oublié. |
| **Sous-totaux et totaux** | Rubriques (A)…(I) en gras + barres grises TOTAL I/II/III/I+II+III. | Double comptage, total pris pour un poste, texte blanc sur fond gris moins lisible. |
| **Nombre de colonnes différent actif / passif** | 4 colonnes à l'actif, 2 au passif. | Un schéma unique à 4 colonnes force le modèle à « remplir » des colonnes inexistantes. |
| **Date « 31/12/2024 »** | En-tête. | Lecture « 3112 » comme année ; il faut extraire la date entière. |
| **Unité non indiquée** | Aucune mention « en dirhams » / « en milliers de DH ». | On garde l'unité imprimée ; ne pas convertir arbitrairement. |
| **Coquille dans le document** | Le total passif est imprimé « TOTAL **l**+II+III » (L minuscule). | Les règles de correspondance par libellé doivent être tolérantes. |
| **Libellés longs, alignement à droite** | Montants alignés à droite, loin du libellé. | Associer le bon montant à la bonne ligne sur une page dense. |
| Scans réels (généralisation) | Ce PDF est numérique (propre), mais les vrais bilans sont souvent scannés : inclinaison, flou, bruit, compression JPEG. | Erreurs de lecture de chiffres. → on teste aussi un **scan dégradé synthétique**. |

## 3. Prétraitement (`src/preprocess.py`)

1. **Rendu PDF → PNG à 200 DPI** (1654 × 2339 px). On n'envoie jamais le PDF : les images ne contiennent pas la couche texte.
2. **Masquage dans les pixels** de la zone d'identité (raison sociale + Article IS), localisée par les coordonnées de la couche texte (zone de repli fixe pour un scan sans texte).
3. **Nettoyage** : niveaux de gris, redressement (détection des règles horizontales par Hough ; testé : −1,2° détecté pour 1,2° appliqué), contraste CLAHE.
4. **Bandes (strips)** : la page est découpée au bas de chaque barre grise TOTAL → une bande par masse (immobilisé / circulant / trésorerie), chacune précédée du titre et de l'en-tête de colonnes. Objectif : moins de lignes par appel pour les petits VLM locaux.
5. **Scan dégradé synthétique** (rotation 1,2°, flou, bruit, réduction 75 %, JPEG qualité 45) pour mesurer la robustesse.

Sorties : `data/images/bilan_group_9/{masked,clean,strips,degraded}/` et `preprocess_report.json`.

## 4. Référence annotée (`src/reference.py`)

La couche texte du PDF numérique sert à construire automatiquement la vérité terrain
(mots + coordonnées → lignes par ordonnée, colonnes par les règles verticales détectées dans l'image).
Elle est **contrôlée** par les identités comptables : 46/46 sommes postes → rubrique exactes et
actif = passif pour N et N-1. Elle sert **uniquement à l'évaluation** ; elle n'est jamais transmise aux modèles.
Fichier : `outputs/reference/bilan_group_9_reference.json`.
