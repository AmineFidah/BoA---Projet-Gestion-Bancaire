# data/ — copies of the files the scripts need

Copied on 1 Nov 2026 from the BoA project folders (`Data/` has since been renamed `Regression_Deprecated/`) so that `Regression/` runs on its own
(`python3 run_all.py`). The originals in `BoA/Regression_Deprecated` and `BoA/Docs` are unchanged.
If an original is updated, copy it here again and rerun.

| File | Copied from | Role | Bytes | MD5 |
|---|---|---|---|---|
| `Donnees_completes1.xlsx` | `BoA/Regression_Deprecated/Donnees_completes1.xlsx` | 9 macro variables + annual VIX, 25 countries x 2010-2025 (sheet Donnees) | 77540 | `9e6c2c429207c38f85a0a9e6fb059e88` |
| `lambda_panel.xlsx` | `BoA/Regression_Deprecated/lambda_panel.xlsx` | lambda by country-year: CDS (SA, Egypt) and generated spread s_gen (Kenya, Uganda) | 20392 | `52b09146cec567f0cc6160f71457495c` |
| `CDS_year_end_spreads.xlsx` | `BoA/Regression_Deprecated/CDS_year_end_spreads.xlsx` | 5y CDS yearly range (min, max, year-end): rebuilds the CDS annual level | 20781 | `3c54c4fefe34682411ba106e9083dbe9` |
| `local_yield_conversion.xlsx` | `BoA/Regression_Deprecated/local_yield_conversion.xlsx` | local 5y yields, US Treasury, expected inflation, z (Kenya, Uganda, Nigeria, Zambia); r for convention B | 27075 | `2f4a870f9dc4fc090609223baf2eda13` |
| `DGS5.csv` | `BoA/Regression_Deprecated/DGS5.csv` | FRED DGS5, US 5y Treasury, daily 2010-2025 (check of r) | 66102 | `ee094e40db55947f46459751f2dd910c` |
| `imf-dm-export-20261031.xls` | `BoA/Regression_Deprecated/imf-dm-export-20261031.xls` | IMF WEO inflation (PCPIPCH): Kenya, Nigeria, Uganda, Zambia, aggregates | 12800 | `b06df824fdcb25e1f2ce44871684ae1b` |
| `imf-dm-export-20261031(1).xls` | `BoA/Regression_Deprecated/imf-dm-export-20261031(1).xls` | IMF WEO inflation (PCPIPCH): Egypt, South Africa, aggregates | 10752 | `e9b20b6e6d63e3da7d4a92d5a6cfa47a` |
| `reference_R/pc_scores_all.csv` | `BoA/Regression_Deprecated/pc_scores_all.csv` | R run output: PCA scores (reproduction check; orientation of the PCA axes) | 30491 | `f25a0169b834ad13e8d20c31faf73f60` |
| `reference_R/training_data_PC.csv` | `BoA/Regression_Deprecated/training_data_PC.csv` | R run output: training rows (reproduction check) | 5372 | `2c7b5cfa46ed18195d936cddc1e72158` |
| `reference_R/model_summary.xlsx` | `BoA/Docs/model_summary.xlsx` | R run summary workbook (reproduction checks) | 30749 | `b201619c98987808c89aa103288048ec` |

Other inputs: `../inputs/egypt_debt_npl.csv` (published Egypt debt and NPL, sources in `../inputs/SOURCES.md`).
