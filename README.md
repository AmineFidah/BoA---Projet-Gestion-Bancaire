# Expansion de Bank of Africa en Afrique

Projet « Gestion bancaire » : dans quels pays BoA doit-elle développer son crédit, dans quel ordre et jusqu'où ?
Le plan du projet est dans `Docs/pipeline_BoA_3.pdf`, la synthèse de tout le travail dans `Synthese/synthese_BoA.pdf`.

## Branches

Chaque étape a sa branche. Une branche contient son étape et celles dont elle dépend.

| Branche | Contenu | Dépend de |
|---|---|---|
| `main` | étapes 1 à 4 : choix des pays, ACP, intensités de défaut, régression (`Regression/`) | — |
| `etape5-copule` | copule à un facteur : pertes, VaR, ES, capital économique (`Copule/`) | `main` |
| `etape6-rendement` | marge nette et coefficient d'exploitation jusqu'en 2025 (`Rendement/`) | `main` |
| `etape7-raroc` | rendement, RAROC, vagues d'expansion (`Raroc/`) | étapes 5 et 6 |
| `etape8-bilan` | impact sur le bilan de BoA et solvabilité réglementaire (`Bilan/`) | étape 7 |
| `synthese` | tout le projet et le document de synthèse (`Synthese/`) | étape 8 |

```
main ─┬─ etape5-copule ─────────┐
      └─ etape6-rendement ──────┴─ etape7-raroc ─ etape8-bilan ─ synthese
```

## Dossiers

| Dossier | Étape | Script | Document |
|---|---|---|---|
| `Docs/` | 1 à 4 | — | `pipeline_BoA_3.pdf`, `selection_pays_BoA.pdf`, `regression_lambda__CDS.pdf`, `lambda_eurobond_accurate.pdf` ; sources `.tex` des documents des étapes 5 à 8 |
| `Regression/` | 2 à 4 | `run_all.py` (scripts `01` à `08`) | `Regression/README.md` |
| `Copule/` | 5 | `copule_etape5.py` | `copule_etape5.pdf` |
| `Rendement/` | 6 (données) | `01_fetch_worldbank.py`, `02_complete_2025.py` | voir `Raroc/raroc_etape6_7.pdf`, section 3 |
| `Raroc/` | 6 et 7 | `01_raroc.py` | `raroc_etape6_7.pdf` |
| `Bilan/` | 8 | `01_bilan.py` | `bilan_etape8.pdf` |
| `Synthese/` | toutes | — | `synthese_BoA.pdf` |
| `Regression_Deprecated/` | 2 à 4 | ancienne version en R, plus utilisée | — |

## Refaire les calculs

Depuis la racine du dépôt, dans cet ordre (Python 3 avec numpy, pandas, scipy, openpyxl, matplotlib) :

```
python Regression/run_all.py
python Copule/copule_etape5.py
python Rendement/01_fetch_worldbank.py
python Rendement/02_complete_2025.py
python Raroc/01_raroc.py
python Bilan/01_bilan.py
```

Chaque script écrit aussi les tableaux LaTeX de son document. Pour recompiler un PDF, lancer `pdflatex` deux fois
sur sa source dans `Docs/` (par exemple `pdflatex bilan_etape8.tex` depuis `Docs/`), puis déplacer le PDF dans le
dossier de l'étape.
