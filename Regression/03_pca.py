"""Step 3: normalised PCA on the 9 macro variables (400 country-years), as FactoMineR.

(a) Original data: reproduces the R outputs (pc_scores_all.csv, model_summary.xlsx).
(b) Corrected data (Egypt debt/NPL published): the PCA used by the model. K by Marchenko-Pastur.
"""
import os
import numpy as np
import openpyxl
import pandas as pd
import lib

print("=" * 70, "\nSTEP 3 - PCA\n" + "=" * 70)
n, p = 400, len(lib.SHORT)
mp = lib.mp_threshold(n, p)


def eig_table(mu):
    return pd.DataFrame(dict(axis=[f"Dim {k+1}" for k in range(p)], eigenvalue=mu,
                             pct_variance=100 * mu / mu.sum(), cum_pct=100 * np.cumsum(mu) / mu.sum(),
                             kaiser=mu > 1, marchenko_pastur=mu > mp))


# ---------------------------------------------------------------- (a) original data = R
print("\n(a) Original data (Egypt column-mean fill) - reproduction of the R run")
macro0, res0, scores0, _, _ = lib.build_panel(corrected=False)
ref = pd.read_csv(os.path.join(lib.REF, "pc_scores_all.csv"))
mm = scores0.merge(ref, on=["Country", "Year"], suffixes=("", "_R"))
lib.check("PC1-PC3 scores, 400 country-years", mm[["PC1", "PC2", "PC3"]].values,
          mm[["PC1_R", "PC2_R", "PC3_R"]].values, 1e-6, "data/reference_R/pc_scores_all.csv (R)")
ws = openpyxl.load_workbook(os.path.join(lib.DOCS, "model_summary.xlsx"), data_only=True)["PCA axes"]
eig_xlsx = [r[1] for r in ws.iter_rows(min_row=2, max_row=10, values_only=True)]
lib.check("eigenvalues", res0["eig"], eig_xlsx, 1e-3, "data/reference_R/model_summary.xlsx 'PCA axes'")
long_names = list(lib.MACRO.keys())
corr_rows = {r[0]: r[1:4] for r in ws.iter_rows(values_only=True) if r[0] in long_names}
lib.check("variable-axis correlations", res0["var_coord"][:, :3], np.array([corr_rows[v] for v in long_names], float),
          1e-3, "data/reference_R/model_summary.xlsx 'PCA axes'")
lib.save(eig_table(res0["eig"]), "03_pca_eigenvalues_original.csv")

# ---------------------------------------------------------------- (b) corrected data = model
print("\n(b) Corrected data (Egypt debt and NPL published) - PCA used by the model")
macro, res, scores, train, flips = lib.build_panel(corrected=True)
mu = res["eig"]
eig = eig_table(mu)
print(eig.round(4).to_string(index=False))
K = int((mu > mp).sum())
print(f"\n  Marchenko-Pastur threshold (1+sqrt(p/n))^2 = {mp:.4f} -> keeps {K} axes (Kaiser would keep {int((mu > 1).sum())})")
assert K == lib.K_MAIN, "Marchenko-Pastur no longer gives K_MAIN axes"
print("  Sign flips applied to keep the R orientation:", flips)
lib.save(eig, "03_pca_eigenvalues.csv")

load = pd.DataFrame(res["var_coord"][:, :3], index=lib.SHORT, columns=["corr_PC1", "corr_PC2", "corr_PC3"])
for k in range(3):
    load[f"eigvec_PC{k+1}"] = res["V"][:, k]
load["corr_PC1_original"], load["corr_PC2_original"] = res0["var_coord"][:, 0], res0["var_coord"][:, 1]
load["mean"], load["sd_n"] = res["mean"], res["sd"]
print("\n  Correlation of each variable with PC1-PC2 (corrected vs original):")
print(load[["corr_PC1", "corr_PC2", "corr_PC1_original", "corr_PC2_original"]].round(3).to_string())
lib.save(load.reset_index().rename(columns={"index": "variable"}), "03_pca_loadings.csv")

eg = scores[scores.Country == "Egypt"][["Year", "PC1", "PC2"]].merge(
    scores0[scores0.Country == "Egypt"][["Year", "PC1", "PC2"]], on="Year", suffixes=("", "_original"))
print("\n  Egypt scores, corrected vs original:")
print(eg.round(3).to_string(index=False))
lib.save(eg, "03_egypt_scores_change.csv")

print("\n  Score variance (divisor n) =", np.round(scores[["PC1", "PC2"]].var(ddof=0).values, 4), "= first eigenvalues")
print("  Correlations among regressors on the 52 training rows:")
print(train[["PC1", "PC2", "VIX"]].corr().round(3).to_string())
print("  PC1 range by training country:")
print(train.groupby("Country")[["PC1", "PC2"]].agg(["min", "max"]).round(2).to_string())
lib.save(scores, "03_pc_scores_all.csv")
lib.save_checks("03_checks.csv")
