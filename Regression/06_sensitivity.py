"""Step 6: how much the results depend on each choice.

Each variant changes one thing from the final model (E). The PCA is recomputed only when the
macro data change (original vs corrected Egypt).
  A-D  the path from the R run to the model with Uganda (original data K=3 -> K=2 -> Egypt corrected -> convention B)
  E    FINAL MODEL: corrected Egypt, K = 2, convention B, Uganda excluded
  F-K  E with one change: K = 3, no VIX, convention A, generated lambda = s/LGD, without Egypt 2020-21, CDS only
"""
import numpy as np
import pandas as pd
import lib

print("=" * 70, "\nSTEP 6 - sensitivity\n" + "=" * 70)
panels = {(c, cv, ex): lib.build_panel(c, cv, ex) for c, cv, ex in
          [(False, "A", ()), (True, "A", ()), (True, "B", ()), (True, "B", ("Uganda",)), (True, "A", ("Uganda",)),
           (True, "CDS", ("Uganda",))]}
show = ["Botswana", "South Africa", "Kenya", "Egypt", "Uganda", "Nigeria", "Mali", "Congo, Dem. Rep."]
M = (True, "B", ("Uganda",))
V = [("A R run: original, K=3, conv A, with Uganda", (False, "A", ()), 3, True, None),
     ("B original, K=2, conv A, with Uganda", (False, "A", ()), 2, True, None),
     ("C corrected, K=2, conv A, with Uganda", (True, "A", ()), 2, True, None),
     ("D corrected, K=2, conv B, with Uganda", (True, "B", ()), 2, True, None),
     ("E FINAL: corrected, K=2, conv B, without Uganda", M, 2, True, None),
     ("F E with K=3", M, 3, True, None),
     ("G E without VIX", M, 2, False, None),
     ("H E with convention A", (True, "A", ("Uganda",)), 2, True, None),
     ("I E with generated lambda = s/LGD", (True, "CDS", ("Uganda",)), 2, True, None),
     ("J E without Egypt 2020-21", M, 2, True, lambda d: d.Source != "CDS (interpolated)"),
     ("K E, CDS only", M, 2, True, lambda d: d.Source.str.startswith("CDS"))]
rows = []
for name, key, K, vix, keep in V:
    _, _, scores, train, _ = panels[key]
    d = train[keep(train)].reset_index(drop=True) if keep else train
    X, names = lib.design(d, K, vix)
    f = lib.ols(d.log_lambda.values, X)
    cl = lib.cluster_se(X, f["e"], d.Country.values, f["XtX_inv"])
    lo, _, _, rmse, bench = lib.loco(d, K, vix)
    r = dict(variant=name, n=len(d), countries=d.Country.nunique(), sigma=f["sigma"], r2=f["r2"],
             loco_rmse=rmse, bench_rmse=bench, b_PC1_without_SA=lo.set_index("country_left_out")["b_PC1"].get("South Africa", np.nan))
    for n_, b, se in zip(names, f["b"], cl):
        r[f"b_{n_}"], r[f"tcl_{n_}"] = b, b / se
    pr = scores[scores.Year == 2025].reset_index(drop=True)
    X0, _ = lib.design(pr, K, vix)
    lam = dict(zip(pr.Country, np.exp(X0 @ f["b"])))
    for c in show:
        r[f"lambda25_{c}"] = lam[c]
    rows.append(r)
out = pd.DataFrame(rows)
pd.set_option("display.width", 260)
print(out[["variant", "n", "countries", "sigma", "r2", "loco_rmse", "bench_rmse", "b_PC1_without_SA"]].round(4).to_string(index=False))
print()
print(out[["variant"] + [c for c in out.columns if c.startswith("b_") and c != "b_PC1_without_SA"]].round(4).to_string(index=False))
print()
print(out[["variant"] + [c for c in out.columns if c.startswith("tcl_")]].round(2).to_string(index=False))
print()
print(out[["variant"] + [c for c in out.columns if c.startswith("lambda25_")]].round(4).to_string(index=False))
lib.save(out, "06_sensitivity.csv")
