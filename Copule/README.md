# Étape 5.1 : copule à un facteur, défauts

Implémente la section 5.1 de `Docs/pipeline_BoA_3.pdf` (copule gaussienne à un facteur, formule de Vasicek) sur les 22 pays de `Docs/selection_pays_BoA.pdf`. Le canal de change (section 5.2) n'est pas inclus : la LGD reste fixe à 60 %.

```
python Copule/copule_etape5.py
```

La démarche, les calculs et les résultats sont expliqués dans `Docs/copule_etape5.pdf`. Pour recompiler le PDF après avoir relancé le script : `pdflatex copule_etape5.tex` (deux fois) depuis le dossier `Docs`.

## Entrée
- `Docs/model_summary.xlsx`, feuille « Predictions 2025 » : λ prédit et λ haut (étape 4). Le λ observé 2025 le remplace quand il existe (Afrique du Sud : CDS ; Kenya, Ouganda : générés).

## Sorties
- `copule_resultats.xlsx`
  - **Inputs** : PD, PD haute, EAD par pays
  - **Capital** : EL_i, C_i (contribution à l'ES), EC_i = C_i − EL_i, avec ρ = 0,12
  - **Portfolio** : EL, VaR 99 %, ES 99 %, EC total
  - **Scenarios** : DR_i(m_s) et L_i(m_s) pour chaque scénario et chaque pays
  - **Grid L(m)** : L_i(m) sur la grille
  - **Validation** : E[DR(M)] = PD
  - **Monte Carlo** : vérification de EL, VaR et ES par tirage de M seul, puis par tirage de chaque emprunteur
- `copule_pertes.png` : L(m) avec la VaR et l'ES, et EC_i / EAD_i par pays.
- `copule_tables.tex` : les tableaux du PDF, réécrits à chaque exécution du script.

Pour l'étape 7 : `RAROC_i = (Π_i − EL_i) / EC_i`, avec EL_i et EC_i pris dans la feuille Capital.
L'EAD vaut 1 000 MDH pour tous les pays tant que les encours ne sont pas collectés. Le RAROC n'en dépend pas.
