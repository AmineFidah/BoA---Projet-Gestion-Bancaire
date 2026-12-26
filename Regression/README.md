# Regression — main regression folder (BoA project)

**This is the regression folder to use.** It covers steps 2 to 4 of the project (see `../README.md`
for the whole repository). It estimates the sovereign default intensity λ for the
Bank of Africa pipeline and produces the final model. It replaces `../Regression_Deprecated/`
(the original R workflow), which is kept for reference only and should no longer be edited or run.

## Final outputs

| File | What it is |
|---|---|
| `model_summary_final.xlsx` | **Final model summary** (Model summary, Training fit, Predictions 2025, PCA axes, Robustness, Notes). Same layout as the deprecated `Docs/model_summary.xlsx`; coefficients computed in the sheet with LINEST. |
| `pca_var_dim12_final.png` | **PCA, Dim 1 vs Dim 2** of the final model (correlation circle, arrows coloured by contribution). |
| `results/05_predictions_2025.csv` | **λ and PD by country in 2025.** Read by step 5 (`../Copule/copule_etape5.py`): rerun steps 5 to 8 if it changes. |
| `../Docs/regression_lambda__CDS.pdf` | Document explaining every step, formula and number of this folder. |
| `../Docs_v2/` | The same method in seven short documents; start with `00_vue_ensemble.pdf`. |

## Final model

$\log\lambda = a + b_1\,\mathrm{PC1} + b_2\,\mathrm{PC2} + c\,\mathrm{VIX} + \varepsilon$, OLS on 39 country-years:

| Choice | Value | Where it is set |
|---|---|---|
| Calibration countries | South Africa, Egypt (5y CDS), Kenya (generated from local yields) | `EXCLUDE = ("Uganda",)` in `lib.py` |
| PCA | normalised, 9 macro variables, 400 country-years; **K = 2** axes (Marchenko–Pastur) | `K_MAIN` in `lib.py` |
| Egypt public debt and NPL | published values (IMF WEO, World Bank, Central Bank of Egypt) instead of the column-mean fill | `inputs/egypt_debt_npl.csv`, sources in `inputs/SOURCES.md` |
| CDS → λ | λ = s / LGD, LGD = 60 % | `lib.py` |
| Generated spread → λ (Kenya) | **convention B**, recovery paid at default (`../Docs/lambda_eurobond_accurate.pdf`) | `CONVENTION = "B"` in `lib.py` (`"A"`, `"B"` or `"CDS"`) |

Estimates: b₁ = −0.391 (PC1, institutions, p < 0.001), b₂ = +0.081 (PC2, fiscal stress, n.s.),
c = +0.0073 (VIX, n.s.); R² = 0.71; leave-one-country-out error 44 % below a no-variable benchmark.
Uganda is excluded because its generated λ contradicts its fundamentals and alone reversed the sign
of PC2 (`results/04_uganda_diagnostics.csv`, section 7.4 of `../Docs/regression_lambda__CDS.pdf`).

## Run it

```
python3 Regression/run_all.py        # or, from inside the folder: python3 run_all.py
```

Requirements: Python 3 with numpy, pandas, openpyxl, xlrd, matplotlib (no scipy, no statsmodels, no R).
After a rerun, open `model_summary_final.xlsx` once in Excel (or LibreOffice) so its formulas recalculate.

## Folder layout — self-contained

The folder carries every file the code reads and runs from any location. Nothing outside it is read or written.

```
Regression/
├── model_summary_final.xlsx   final model summary          (written by 07_excel.py)
├── pca_var_dim12_final.png    final PCA figure             (written by 08_pca_plot.py)
├── README.md
├── lib.py, 01-08_*.py, run_all.py
├── data/                      copies of the 7 input files from the old Data/ folder
│   │                          (now Regression_Deprecated/); list, roles and MD5 in data/MANIFEST.md
│   └── reference_R/           outputs of the original R run (pc_scores_all.csv, training_data_PC.csv,
│                              model_summary.xlsx), used for the reproduction checks and to orient the PCA axes
├── inputs/                    egypt_debt_npl.csv + SOURCES.md (published Egypt debt and NPL)
└── results/                   intermediate outputs (CSV tables, report.txt, all_checks.csv)
```

| Script | What it does | Main outputs (in `results/` unless stated) |
|---|---|---|
| `lib.py` | settings (`K_MAIN`, `CONVENTION`, `EXCLUDE`), paths, loaders, credit formulas (convention A, B, s/LGD), PCA (FactoMineR convention), OLS, CR1 clustered SE, VIF, Student t, leave-one-country-out, reproduction checks | |
| `01_lambda.py` | rebuilds λ: CDS geometric midpoint, Egypt interpolation, generated Kenya/Uganda; checks the yield-conversion inputs against the IMF and DGS5 files; conventions A / B / s-LGD | `01_lambda_rebuilt.csv`, `01_generated_z_shift.csv`, `01_similarity_screen.csv`, `01_generated_conventions.csv` |
| `02_macro.py` | flags series filled with one value, replaces Egypt debt/NPL, WGI scale, VIX | `02_constant_series.csv`, `02_egypt_replacement.csv`, `02_macro_corrected.csv` |
| `03_pca.py` | normalised PCA on 9 variables × 400 country-years, Kaiser vs Marchenko–Pastur | `03_pca_eigenvalues.csv`, `03_pca_loadings.csv`, `03_pc_scores_all.csv` |
| `04_regression.py` | final model: OLS, VIF, leave-one-country-out vs benchmark; Uganda diagnostics | `04_coefficients.csv`, `04_fit_stats.csv`, `04_loco.csv`, `04_training_fit.csv`, `04_uganda_diagnostics.csv` |
| `05_predictions.py` | λ, 1-year PD and 95 % one-sided upper bound for all 25 countries in 2025 | `05_predictions_2025.csv` |
| `06_sensitivity.py` | one change at a time from the final model (K, VIX, convention, Uganda, CDS only, interpolated years) | `06_sensitivity.csv` |
| `07_excel.py` | final workbook | `model_summary_final.xlsx` (top of the folder) |
| `08_pca_plot.py` | PCA correlation circle, Dim 1 vs Dim 2 | `pca_var_dim12_final.png` (top of the folder) |
| `run_all.py` | runs 01–08, writes `report.txt` and `all_checks.csv` | |

`results/all_checks.csv` lists every comparison with the files of the original R run
(MATCH = reproduced exactly, DIFFERS = could not be reproduced from the files in the folder).
Currently 33 MATCH, 1 DIFFERS: the generated spreads of Kenya and Uganda, which need the US
expected-inflation series actually used (likely FRED T5YIE) and South African local yields.

## Deprecated: `../Regression_Deprecated/`

The former `Data/` folder: the R scripts (`pca_training_data.R`, `ACP.R`), their outputs
(`training_data_PC.csv`, `pc_scores_all.csv`, `pca_var_dim*.png`, `pca_3d_variables.html`) and the
original data workbooks. Together with `../Docs/model_summary.xlsx` it is the **previous version** of
the model, superseded on 1 Nov 2026:

| | Deprecated (R) | Main (this folder) |
|---|---|---|
| PCA axes | K = 3 | K = 2 (Marchenko–Pastur) |
| Egypt debt and NPL | column-mean fill (46.6 % and 8.24 %, all years) | published values |
| Generated λ | convention A (recovery at maturity) | convention B (recovery at default) |
| Calibration countries | South Africa, Egypt, Kenya, Uganda (52 rows) | South Africa, Egypt, Kenya (39 rows) |
| Clustered SE, validation, predictions | numbers in `Docs/model_summary.xlsx`, no script | computed by scripts 04–07 |

Do not edit it: this folder works from its own copies in `data/`. If an original data workbook
must be updated, update the copy in `data/` and rerun. The deprecated run is still reproduced
exactly by part (a) of steps 3–5, which is how `all_checks.csv` verifies it.
