# Expansion de Bank of Africa en Afrique

Projet « Gestion bancaire » : dans quels pays BoA doit-elle développer son crédit, dans quel ordre et jusqu'où ?
Le plan du projet est dans `Docs/pipeline_BoA_3.pdf`, la synthèse de tout le travail dans `Synthese/synthese_BoA.pdf`.

## Organisation

Tout le projet est sur `main` : les huit étapes et la synthèse. Chaque dossier de calcul lit les résultats des précédents.

```
Regression (2 à 4) ─ Copule (5) ─┐
                                 ├─ Raroc (6 et 7) ─ Bilan (8)
              Rendement (6) ─────┘
```

`Bilan/` relit aussi les scénarios de `Copule/`.

Les branches `etape5-copule`, `etape6-rendement`, `etape7-raroc`, `etape8-bilan` et `synthese` ont servi à développer
chaque étape. Elles sont toutes fusionnées dans `main`.

## Dossiers

| Dossier | Étape | Script | Résultats | Document |
|---|---|---|---|---|
| `Regression/` | 2 à 4 | `run_all.py` (scripts `01` à `08`) | `model_summary_final.xlsx`, `results/` | `Regression/README.md`, `Docs/regression_lambda__CDS.pdf`, `Docs_v2/` |
| `Copule/` | 5 | `copule_etape5.py` | `copule_resultats.xlsx` | `copule_etape5.pdf` |
| `Rendement/` | 6 (données) | `01_fetch_worldbank.py`, `02_complete_2025.py` | `data/m_ce_2025.csv` | `Raroc/raroc_etape6_7.pdf`, section 3 |
| `Raroc/` | 6 et 7 | `01_raroc.py` | `raroc_resultats.xlsx`, `raroc_2025.csv` | `raroc_etape6_7.pdf` |
| `Bilan/` | 8 | `01_bilan.py` | `bilan_resultats.xlsx`, `bilan_ratios.csv`, `bilan_capacite.csv` | `bilan_etape8.pdf` |
| `Synthese/` | toutes | — | — | `synthese_BoA.pdf` |
| `Docs/` | toutes | — | — | documents des étapes 1 à 4 et sources `.tex` des étapes 5 à 8 et de la synthèse |
| `Docs_v2/` | 2 à 4 | — | — | le risque de défaut en sept documents courts |
| `Regression_Deprecated/` | 2 à 4 | ancienne version en R, plus utilisée | — | — |

## Documents des étapes 1 à 4

Pour découvrir cette partie, commencer par `Docs_v2/00_vue_ensemble.pdf`. Il signale aussi les points de `Docs/` qui ont été corrigés depuis.

| `Docs_v2/` | Contenu |
|---|---|
| `00_vue_ensemble` | le pipeline de λ, étape par étape |
| `01_donnees_explicatives` | les neuf variables et le traitement des données manquantes |
| `02_cds` | du CDS souverain à λ |
| `03_eurobonds_conventions` | du spread d'une Eurobond à λ, conventions A et B |
| `04_obligations_locales_PPA` | spread en dollars à partir d'obligations en monnaie locale |
| `05_calibration_afrique_du_sud` | recalage de ce spread sur le CDS sud-africain |
| `06_acp_regression` | ACP, régression et prédictions |

| `Docs/` | Contenu |
|---|---|
| `selection_pays_BoA.pdf` | étape 1 : le choix des 22 pays |
| `pipeline_BoA_3.pdf` | le plan de départ du projet |
| `regression_lambda__CDS.pdf` | tous les calculs de la régression en détail |
| `lambda_eurobond_accurate.pdf` | démonstration des conventions A et B (en anglais, source `lambda_eurobond.tex`) |
| `ajustement_PPA.pdf` | l'ajustement par la parité des pouvoirs d'achat |

Anciennes versions, gardées pour mémoire : `pipeline_BoA_2.pdf`, `regression_lambda_CDS.pdf` (un seul `_` avant `CDS`) et `model_summary.xlsx`.

## Refaire les calculs

Depuis la racine du dépôt, dans cet ordre (Python 3 avec numpy, pandas, scipy, openpyxl, xlrd, matplotlib) :

```
python Regression/run_all.py
python Copule/copule_etape5.py
python Rendement/01_fetch_worldbank.py
python Rendement/02_complete_2025.py
python Raroc/01_raroc.py
python Bilan/01_bilan.py
```

`01_fetch_worldbank.py` télécharge les données de la Banque mondiale et du FMI : il lui faut Internet. Ces données sont
déjà dans `Rendement/data/`, on peut donc sauter cette ligne.

## Recompiler les documents

Les scripts de `Copule/`, `Raroc/` et `Bilan/` écrivent aussi les tableaux LaTeX repris dans les documents. Lancer
`pdflatex` deux fois depuis le dossier de la source, car les chemins sont relatifs :

- **Étapes 5 à 8 et synthèse** : la source est dans `Docs/` (par exemple `pdflatex bilan_etape8.tex`) ; déplacer ensuite le PDF dans
  `Copule/`, `Raroc/`, `Bilan/` ou `Synthese/`.
- **`Docs_v2/`** : le PDF reste à côté de sa source.
