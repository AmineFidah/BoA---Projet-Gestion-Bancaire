# Étape 5 : copule à un facteur, défauts et change

Implémente la section 5 de `Docs/pipeline_BoA_3.pdf` sur les 22 pays de `Docs/selection_pays_BoA.pdf`.

```
python Copule/copule_etape5.py
```

## Entrées
- `Docs/model_summary.xlsx`, feuille « Predictions 2025 » : λ prédit et λ haut (étape 4). Le λ observé 2025 le remplace quand il existe (Afrique du Sud : CDS ; Kenya, Ouganda : générés).
- `fx_usd_monthly_raw.csv` : médiane mensuelle des cours journaliers USD/devise (Yahoo Finance), 2020-11 à 2026-10.
- `fx_usd_annual_worldbank.csv` : cours officiels annuels USD/AOA et USD/MAD (Banque mondiale), car Yahoo n'a pas d'historique du kwanza.

## Choix faits sur le change (à remplacer par les cours Bank Al-Maghrib dès qu'on les a)
- δ et σ : moyenne et écart-type annualisés des variations log mensuelles de la devise contre le MAD, sur 60 mois.
- MAD reconstruit à partir de son panier (60 % EUR, 40 % USD), car la série Yahoo USD/MAD est trop bruitée.
- XOF, XAF et DJF calculés avec leurs parités fixes (655,957 par EUR, 177,721 par USD), car les cotations Yahoo du XOF s'écartent jusqu'à 17 % de la parité.
- Angola : 5 variations annuelles seulement, donc σ est peu précis.

## Sorties
- `copule_resultats.xlsx`
  - **Inputs** : PD, PD haute, δ, σ, ω, EAD par pays
  - **Capital** : EL_i, C_i (contribution à l'ES), EC_i = C_i − EL_i, en configuration de référence (ρ = 0,12, J = 0)
  - **Portfolio** : EL, VaR 99 %, ES 99 %, EC total
  - **Scenarios** : pour chaque scénario et chaque pays, DR_i(m_s), d_i(m_s), LGD_i(m_s), L_i(m_s)
  - **Grid L(m)** : L_i(m) sur la grille
  - **Validation** : E[DR(M)] = PD et d_i(0) = 1 − e^(−δ_i)
- `copule_pertes.png` : L(m) avec la VaR et l'ES, et EC_i / EAD_i par pays.

Pour l'étape 6 : `Π_i(M) = Π_i^loc (1 − d_i(M))`, avec d_i(m_s) pris dans la feuille Scenarios.
Pour l'étape 7 : `RAROC_i = (Π_i(0) − EL_i) / EC_i`, avec EL_i et EC_i pris dans la feuille Capital.
L'EAD vaut 1 000 MDH pour tous les pays tant que les encours ne sont pas collectés. Le RAROC n'en dépend pas.
