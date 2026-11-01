"""Step 5: predictions for every country in 2025 (latest year of the macro panel).

(a) Original data, K = 3: compared with data/reference_R/model_summary.xlsx 'Predictions 2025'.
(b) Model (corrected Egypt, K = 2):
    lambda_hat = exp(x0'b),  PD = 1 - exp(-lambda_hat)
    lambda_high = exp(x0'b + q * sigma * sqrt(1 + h0)),  h0 = x0'(X'X)^-1 x0,  q = 1.645
exp(x0'b) estimates the median of lambda; the mean under log-normal errors is exp(x0'b + sigma^2/2).
"""
import os
import numpy as np
import openpyxl
import pandas as pd
import lib

print("=" * 70, "\nSTEP 5 - predictions 2025\n" + "=" * 70)


def predict(corrected, K):
    _, _, scores, train, _ = lib.build_panel(corrected)
    X, _ = lib.design(train, K)
    fit = lib.ols(train["log_lambda"].values, X)
    s, A = fit["sigma"], fit["XtX_inv"]
    q_t = lib.t_quantile(0.05, fit["n"] - fit["k"])
    pr = scores[scores.Year == 2025].copy()
    X0, _ = lib.design(pr, K)
    pr["pred_log_lambda"] = X0 @ fit["b"]
    pr["lambda_hat"] = np.exp(pr.pred_log_lambda)
    pr["PD_1y"] = 1 - np.exp(-pr.lambda_hat)
    pr["h0"] = np.einsum("ij,jk,ik->i", X0, A, X0)
    pr["lambda_high_1645"] = np.exp(pr.pred_log_lambda + 1.645 * s * np.sqrt(1 + pr.h0))
    pr["lambda_high_t"] = np.exp(pr.pred_log_lambda + q_t * s * np.sqrt(1 + pr.h0))
    pr["lambda_mean_lognormal"] = np.exp(pr.pred_log_lambda + s ** 2 / 2)
    pr["h0_max_training"] = np.einsum("ij,jk,ik->i", X, A, X).max()
    lo, hi = train.PC1.min(), train.PC1.max()
    pr["outside_training_PC1_range"] = (pr.PC1 < lo) | (pr.PC1 > hi)
    pr["in_training"] = pr.Country.isin(train.Country.unique())
    allam = lib.load_lambda_panel(lib.CONVENTION if corrected else "A")
    pr["observed_lambda_2025"] = pr.Country.map(allam[allam.Year == 2025].set_index("Country")["lambda"])
    return pr.sort_values("pred_log_lambda").reset_index(drop=True), fit, q_t, (lo, hi)


# (a) reproduction
pr0, _, _, _ = predict(False, 3)
ws = openpyxl.load_workbook(os.path.join(lib.DOCS, "model_summary.xlsx"), data_only=True)["Predictions 2025"]
xl = pd.DataFrame([r for r in ws.iter_rows(min_row=4, values_only=True) if r[0] and r[0] != "Country"]).set_index(0)
m = pr0.set_index("Country").loc[xl.index]
src = "data/reference_R/model_summary.xlsx 'Predictions 2025'"
print("\n(a) Reproduction (original data, K = 3)")
lib.check("predicted lambda, 25 countries", m.lambda_hat, xl[6], 1e-4, src)
lib.check("1-year PD", m.PD_1y, xl[7], 1e-4, src)
lib.check("leverage h0", m.h0, xl[8], 1e-4, src)
lib.check("lambda high (q = 1.645)", m.lambda_high_1645, xl[9], 1e-4, src)

# (b) model
pr, fit, q_t, rng = predict(True, lib.K_MAIN)
pr = pr.merge(pr0[["Country", "lambda_hat"]].rename(columns={"lambda_hat": "lambda_hat_original_K3"}), on="Country")
cols = ["Country", "PC1", "PC2", "lambda_hat", "PD_1y", "h0", "lambda_high_1645", "lambda_mean_lognormal",
        "observed_lambda_2025", "in_training", "lambda_hat_original_K3", "outside_training_PC1_range"]
print(f"\n(b) Final model (corrected Egypt, K = {lib.K_MAIN}, convention {lib.CONVENTION}, excluded {lib.EXCLUDE})")
print(pr[cols].round(4).to_string(index=False))
print(f"\n  q t({fit['n'] - fit['k']}) = {q_t:.4f} vs 1.645; exp(sigma^2/2) = {np.exp(fit['sigma'] ** 2 / 2):.4f}")
print(f"  training PC1 range {rng[0]:.3f} to {rng[1]:.3f}; max training leverage {pr.h0_max_training.iloc[0]:.3f}; "
      f"countries outside: {int(pr.outside_training_PC1_range.sum())}")
lib.save(pr[cols + ["PC3", "pred_log_lambda", "lambda_high_t", "VIX"]], "05_predictions_2025.csv")
lib.save_checks("05_checks.csv")
