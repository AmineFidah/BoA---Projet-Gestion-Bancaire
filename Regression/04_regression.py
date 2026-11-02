"""Step 4: the regression.

(a) Reproduction of the R run: original data, log(lambda) ~ PC1 + PC2 + PC3 + VIX,
    compared with data/reference_R/training_data_PC.csv and data/reference_R/model_summary.xlsx.
(b) Final model: corrected Egypt data, K = 2 (Marchenko-Pastur), generated lambda by convention B,
    Uganda excluded (lib.EXCLUDE):
    log(lambda) = a + b1 PC1 + b2 PC2 + c VIX + e
    OLS, classical and country-clustered standard errors, VIF, leave-one-country-out.
"""
import os
import numpy as np
import openpyxl
import pandas as pd
import lib

print("=" * 70, "\nSTEP 4 - regression\n" + "=" * 70)


def fit_table(train, K, vix=True):
    X, names = lib.design(train, K, vix)
    y = train["log_lambda"].values
    fit = lib.ols(y, X)
    df_res = fit["n"] - fit["k"]
    tq = lib.t_quantile(0.025, df_res)
    cl = lib.cluster_se(X, fit["e"], train["Country"].values, fit["XtX_inv"])
    coef = pd.DataFrame(dict(term=names, estimate=fit["b"], se_ols=fit["se"]))
    coef["t_ols"] = coef.estimate / coef.se_ols
    coef["p_ols"] = [lib.t_pvalue(t, df_res) for t in coef.t_ols]
    coef["ci95_low"], coef["ci95_high"] = coef.estimate - tq * coef.se_ols, coef.estimate + tq * coef.se_ols
    coef["effect_on_lambda_of_plus1"] = np.exp(coef.estimate) - 1
    coef.loc[0, "effect_on_lambda_of_plus1"] = np.nan
    G = train["Country"].nunique()
    coef["se_cluster"] = cl
    coef["t_cluster"] = coef.estimate / cl
    coef["cluster_df"] = G - 1
    coef["p_cluster"] = [lib.t_pvalue(t, G - 1) for t in coef.t_cluster]   # Student t with G - 1 df
    # with G clusters the clustered covariance has rank <= G: if G <= number of coefficients it is degenerate
    coef["cluster_reliable"] = G > fit["k"]
    return X, names, y, fit, coef, tq


# ---------------------------------------------------------------- (a) reproduction of R
print("\n(a) Reproduction of pca_training_data.R (original data, K = 3)")
_, _, _, train0, _ = lib.build_panel(corrected=False)
ref = pd.read_csv(os.path.join(lib.REF, "training_data_PC.csv"))
lib.check("training rows (PC1-3, VIX, log lambda), same order", train0[["PC1", "PC2", "PC3", "VIX", "log_lambda"]].values,
          ref[["PC1", "PC2", "PC3", "VIX", "log_lambda"]].values, 1e-6, "data/reference_R/training_data_PC.csv (R)")
X0, names0, y0, fit0, coef0, _ = fit_table(train0, 3)
v0 = lib.vif(X0[:, 1:])
loco0, pred0, _, rmse0, bench0 = lib.loco(train0, 3)
ws = openpyxl.load_workbook(os.path.join(lib.DOCS, "model_summary.xlsx"), data_only=True)["Model summary"]
section, xl_coef, xl_loco, xl_vif, xl_stat = "coef", {}, {}, {}, {}
for r in ws.iter_rows(values_only=True):
    if r[0] is None:
        continue
    k = str(r[0])
    if k.startswith("Validation"):
        section = "loco"
    elif k.startswith("Variance inflation"):
        section = "vif"
    elif section == "coef" and k in names0:
        xl_coef[k] = r
    elif section == "loco" and (k in list(train0.Country.unique()) + ["All countries"] or k.startswith("Benchmark")):
        xl_loco[k[:9]] = r
    elif section == "vif" and k in names0:
        xl_vif[k] = r[1]
    if k in ("Residual standard error", "R²", "Adjusted R²"):
        xl_stat[k] = r[1]
src = "data/reference_R/model_summary.xlsx 'Model summary'"
lib.check("estimates", fit0["b"], [xl_coef[n][1] for n in names0], 1e-4, src)
lib.check("OLS standard errors", fit0["se"], [xl_coef[n][2] for n in names0], 1e-4, src)
lib.check("p values (OLS)", coef0.p_ols, [xl_coef[n][4] for n in names0], 1e-4, src)
lib.check("95% CI bounds", np.r_[coef0.ci95_low, coef0.ci95_high],
          np.r_[[xl_coef[n][5] for n in names0], [xl_coef[n][6] for n in names0]], 1e-4, src)
lib.check("clustered standard errors (CR1)", coef0.se_cluster, [xl_coef[n][8] for n in names0], 1e-4, src)
lib.check("sigma, R2, adj R2", [fit0["sigma"], fit0["r2"], fit0["r2_adj"]],
          [xl_stat["Residual standard error"], xl_stat["R²"], xl_stat["Adjusted R²"]], 1e-4, src)
lib.check("VIF", v0, [xl_vif[n] for n in names0[1:]], 0.01, src)
lib.check("LOCO RMSE by country", loco0.rmse_log, [xl_loco[c[:9]][2] for c in loco0.country_left_out], 1e-4, src)
lib.check("LOCO mean predicted lambda", loco0.mean_lambda_pred, [xl_loco[c[:9]][4] for c in loco0.country_left_out], 1e-4, src)
lib.check("LOCO pooled RMSE, benchmark RMSE", [rmse0, bench0], [xl_loco["All count"][2], xl_loco["Benchmark"][2]], 1e-4, src)
ws2 = openpyxl.load_workbook(os.path.join(lib.DOCS, "model_summary.xlsx"), data_only=True)["Training fit"]
tf = pd.DataFrame([r for r in ws2.iter_rows(min_row=2, values_only=True) if r[0]], columns=[c.value for c in ws2[1]])
tf = train0[["Country", "Year"]].merge(tf, on=["Country", "Year"], how="left")
lib.check("fitted log lambda (52 rows)", fit0["fitted"], tf["Fitted log λ"], 1e-4, "model_summary.xlsx 'Training fit'")
lib.check("LOCO predicted lambda (52 rows)", np.exp(pred0), tf["LOCO predicted λ"], 1e-4, "model_summary.xlsx 'Training fit'")
lib.save(coef0, "04_coefficients_original_K3.csv")

# ---------------------------------------------------------------- (b) model
K = lib.K_MAIN
print(f"\n(b) Final model: corrected Egypt data, K = {K} + VIX, convention {lib.CONVENTION}, excluded: {lib.EXCLUDE}")
_, _, _, train, _ = lib.build_panel(corrected=True)
print("  training rows by country:", train.groupby("Country").size().to_dict())
print("  by source:", train.groupby("Source").size().to_dict())
X, names, y, fit, coef, tq = fit_table(train, K)
pd.set_option("display.width", 250)
print("\n", coef.round(4).to_string(index=False))
print(f"\n  n = {fit['n']}, residual df = {fit['n'] - fit['k']}, sigma = {fit['sigma']:.4f}, R2 = {fit['r2']:.4f}, "
      f"adj R2 = {fit['r2_adj']:.4f}, F = {fit['F']:.2f}, t(0.975) = {tq:.4f}")
v = lib.vif(X[:, 1:])
print("  VIF:", dict(zip(names[1:], np.round(v, 2))))
stats = pd.DataFrame([dict(n=fit["n"], df_resid=fit["n"] - fit["k"], sigma=fit["sigma"], r2=fit["r2"], r2_adj=fit["r2_adj"],
                           F=fit["F"], t975=tq, **{f"VIF_{n_}": x for n_, x in zip(names[1:], v)})])
lib.save(coef, "04_coefficients.csv")
lib.save(stats, "04_fit_stats.csv")

lo, pred, bench, rmse, rmse_b = lib.loco(train, K)
train["fitted_log_lambda"], train["residual"] = fit["fitted"], fit["e"]
train["loco_pred_log_lambda"], train["bench_pred_log_lambda"] = pred, bench
print("\n  Leave-one-country-out:")
print(lo[["country_left_out", "years", "rmse_log", "rmse_log_benchmark", "mean_lambda_obs",
          "mean_lambda_pred", "ratio_pred_obs"]].round(4).to_string(index=False))
print(f"  pooled RMSE model {rmse:.4f} | benchmark {rmse_b:.4f} | reduction {1 - rmse / rmse_b:.1%}")
print("\n  Coefficients when each country is left out:")
print(lo[["country_left_out"] + [f"b_{n}" for n in names]].round(4).to_string(index=False))
lo = pd.concat([lo, pd.DataFrame([dict(country_left_out="ALL (pooled)", years=len(train), rmse_log=rmse,
                                       rmse_log_benchmark=rmse_b)])], ignore_index=True)
lib.save(lo, "04_loco.csv")
lib.save(train, "04_training_fit.csv")
print("\n  Residual mean by country (persistent country effect left in the error):")
print(train.groupby("Country")["residual"].agg(["mean", "std"]).round(3).to_string())
# ---------------------------------------------------------------- (c) why Uganda was dropped (model WITH Uganda)
print("\n(c) Uganda diagnostics (same model estimated with Uganda)")
_, _, _, train, _ = lib.build_panel(corrected=True, exclude=())
X, names = lib.design(train, K)
fit = lib.ols(train["log_lambda"].values, X)
lo, *_ = lib.loco(train, K)
macro = lib.load_macro(corrected=True)
tm = train[["Country", "Year"]].merge(macro, on=["Country", "Year"])
raw = tm.groupby("Country")[["Debt", "Inflation", "GDPgrowth", "NPL", "GovEff", "RuleLaw", "Reserves"]].mean()
bb = dict(zip(names, fit["b"]))
train["log_lambda_adj"] = train.log_lambda - bb["PC1"] * train.PC1 - bb["VIX"] * train.VIX
diag = train.groupby("Country").agg(years=("Year", "size"), PC1=("PC1", "mean"), PC2=("PC2", "mean"),
                                     lam=("lambda", "mean"), log_lambda=("log_lambda", "mean"),
                                     log_lambda_adj_PC1_VIX=("log_lambda_adj", "mean")).join(raw)
loU = lo.set_index("country_left_out")
diag["lambda_pred_by_other_3"] = [loU.loc[c, "mean_lambda_pred"] for c in diag.index]
print(diag.round(3).to_string())
# slope of log lambda (net of PC1, VIX) on PC2 through the 4 country means, with and without Uganda
for lab_, d_ in [("4 countries", diag), ("without Uganda", diag.drop("Uganda"))]:
    sl = np.polyfit(d_.PC2, d_.log_lambda_adj_PC1_VIX, 1)[0]
    print(f"  slope of country-mean log lambda (net of PC1, VIX) on PC2, {lab_}: {sl:+.3f}")
lyw = pd.read_excel(os.path.join(lib.DATA, "local_yield_conversion.xlsx"), sheet_name="Panel")
lyw = lyw[lyw.Country.isin(["Kenya", "Uganda"]) & (lyw["Full year?"] == "Yes")]
zst = lyw.groupby("Country")["Spread z, additive (pp)"].agg(["mean", "min", "max"])
print("  converted local spread z (pp), workbook:\n", zst.round(2).to_string())
diag = diag.join(zst.add_prefix("z_"))
lib.save(diag.reset_index(), "04_uganda_diagnostics.csv")
lib.save_checks("04_checks.csv")
