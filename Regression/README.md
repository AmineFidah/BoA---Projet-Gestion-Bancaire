# regression_check

Independent Python rebuild of the default-intensity regression, written to check
every number in `Data/` and `Docs/model_summary.xlsx` and to feed
`Docs/regression_lambda__CDS.pdf`.

**Self-contained.** The folder carries every file the code reads and runs on its own, from any location:

```
regression_check/
├── data/              copies of the 7 input files from BoA/Data (list, roles and MD5 in data/MANIFEST.md)
│   └── reference_R/   outputs of the original R run (pc_scores_all.csv, training_data_PC.csv, model_summary.xlsx),
│                      used for the reproduction checks and to orient the PCA axes
├── inputs/            egypt_debt_npl.csv + SOURCES.md (published Egypt debt and NPL)
├── lib.py, 01-07_*.py, run_all.py
└── results/           everything the scripts write
```

Nothing outside the folder is read or written. If a file in `BoA/Data` changes, copy it into `data/` again.

Requirements: Python 3, numpy, pandas, openpyxl, xlrd (no scipy, no statsmodels).

**Model (since 1 Nov 2026):** Egypt's public debt and NPL replaced by published values
(`inputs/egypt_debt_npl.csv`, sources in `inputs/SOURCES.md`), K = 2 axes (Marchenko-Pastur), + VIX.
Generated lambda (Kenya, Uganda) converted with convention B, recovery paid at default
(`Docs/lambda_eurobond_accurate.pdf`); switch with `CONVENTION` in `lib.py` ("A", "B" or "CDS" = s/LGD).
Uganda excluded from the final model (`EXCLUDE` in `lib.py`).
**Final outputs:** `results/model_summary_final.xlsx` (model summary) and `results/pca_var_dim12_final.png` (PCA, Dim 1 vs Dim 2)
(written by `07_excel.py`; formulas need a recalculation in Excel or LibreOffice after a rerun).
The original R run (column-mean fill for Egypt, K = 3) is still reproduced and checked in part (a)
of steps 3-5, so `all_checks.csv` keeps comparing with the existing files.

```
python3 regression_check/run_all.py
```

| Script | What it does | Main outputs |
|---|---|---|
| `lib.py` | paths, loaders, credit formulas, PCA (FactoMineR convention), OLS, CR1 clustered SE, VIF, Student t, reproduction checks | |
| `01_lambda.py` | rebuilds lambda: CDS geometric midpoint, Egypt interpolation, generated Kenya/Uganda; checks the yield-conversion inputs against the IMF and DGS5 files; conventions A/B/s-LGD for generated rows | `01_lambda_rebuilt.csv`, `01_generated_z_shift.csv`, `01_similarity_screen.csv`, `01_generated_conventions.csv` |
| `02_macro.py` | flags series filled with one value, replaces Egypt debt/NPL, WGI scale, VIX | `02_constant_series.csv`, `02_egypt_replacement.csv`, `02_macro_corrected.csv` |
| `03_pca.py` | normalised PCA on 9 variables x 400 country-years, Kaiser vs Marchenko-Pastur | `03_pca_eigenvalues.csv`, `03_pca_loadings.csv`, `03_pc_scores_all.csv` |
| `04_regression.py` | OLS, clustered SE, VIF, leave-one-country-out vs benchmark, Uganda diagnostics | `04_coefficients.csv`, `04_loco.csv`, `04_training_fit.csv`, `04_uganda_diagnostics.csv` |
| `05_predictions.py` | lambda, PD, upper bound for all countries in 2025 | `05_predictions_2025.csv` |
| `06_sensitivity.py` | one change at a time: K, Egypt data, VIX, Uganda, CDS only, interpolated years | `06_sensitivity.csv` |
| `07_excel.py` | final model workbook, same layout as `Docs/model_summary.xlsx`, coefficients by LINEST | `model_summary_final.xlsx` |
| `08_pca_plot.py` | correlation circle Dim 1 vs Dim 2 of the final PCA (arrows coloured by contribution) | `pca_var_dim12_final.png` |
| `run_all.py` | runs 01-08, writes `report.txt` and `all_checks.csv` | |

`results/all_checks.csv` lists every comparison with an existing file:
MATCH = reproduced, DIFFERS = could not be reproduced from the files in the folder.
