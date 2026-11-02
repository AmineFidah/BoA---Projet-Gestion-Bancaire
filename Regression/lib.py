"""Shared helpers for the regression check.

Self-contained: reads only ./data (raw inputs), ./data/reference_R (outputs of the original R run,
used for reproduction checks and to orient the PCA axes) and ./inputs. Writes only to ./results.
Writes everything to ./results.
Needs: numpy, pandas, openpyxl, xlrd (no scipy / statsmodels).
"""
import math
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")                  # copies of BoA/Regression_Deprecated files (see data/MANIFEST.md)
REF = os.path.join(DATA, "reference_R")            # R run outputs: pc_scores_all.csv, training_data_PC.csv, model_summary.xlsx
DOCS = REF                                         # model_summary.xlsx (was BoA/Docs)
INPUTS = os.path.join(HERE, "inputs")
OUT = os.path.join(HERE, "results")
os.makedirs(OUT, exist_ok=True)

# Pipeline assumptions (same values as the blue cells of lambda_panel.xlsx)
LGD = 0.6
REC = 1 - LGD          # recovery rate R
T_BOND = 5             # maturity used in the exact bond formula
ALPHA, BETA = 0.826, 0.441   # South Africa mapping, lambda_panel.xlsx Notes

K_MAIN = 2             # number of PCA axes kept (Marchenko-Pastur)
EXCLUDE = ("Uganda",)  # countries dropped from the final model (decision of 1 Nov 2026, see 04_uganda_diagnostics.csv)
CONVENTION = "B"       # generated lambda: "A" recovery at T (closed form, lambda_panel.xlsx),
                       # "B" recovery at default (Docs/lambda_eurobond_accurate.pdf), "CDS" s/LGD

# Column of Donnees_completes1.xlsx -> short name (same as pca_training_data.R)
MACRO = {
    "Public debt (% of GDP)": "Debt",
    "Inflation (avg consumer prices, annual %)": "Inflation",
    "Real GDP growth (annual %)": "GDPgrowth",
    "Current account balance (% of GDP)": "CurrAcc",
    "Government effectiveness": "GovEff",
    "Political stability": "PolStab",
    "Rule of law": "RuleLaw",
    "Non-performing loans rate": "NPL",
    "Total reserves (months of imports)": "Reserves",
}
SHORT = list(MACRO.values())


# ----------------------------------------------------------------- loading
def load_macro(corrected=True):
    """Macro panel. corrected=True replaces Egypt's debt and NPL (column-mean fill
    in Donnees_completes1.xlsx) by published values from inputs/egypt_debt_npl.csv."""
    df = pd.read_excel(os.path.join(DATA, "Donnees_completes1.xlsx"), sheet_name="Donnees")
    df = df[df["Year"].notna()].copy()
    df["Year"] = df["Year"].astype(int)
    df = df.rename(columns=MACRO).rename(columns={"VIX (annuel)": "VIX"})
    df = df[["Country", "Year"] + SHORT + ["VIX"]].reset_index(drop=True)
    if corrected:
        eg = pd.read_csv(os.path.join(INPUTS, "egypt_debt_npl.csv")).set_index("Year")
        m = df.Country == "Egypt"
        df.loc[m, "Debt"] = df.loc[m, "Year"].map(eg["debt_pct_gdp"]).values
        df.loc[m, "NPL"] = df.loc[m, "Year"].map(eg["npl_pct"]).values
        assert not df[SHORT].isna().any().any()
    return df


def load_lambda_panel(convention=CONVENTION):
    """lambda by country-year. CDS rows: lambda = s/LGD (lambda_panel.xlsx, unchanged).
    Generated rows (Kenya, Uganda): spread s_gen from lambda_panel.xlsx converted with
      "A"   recovery at maturity, closed form (the values stored in lambda_panel.xlsx),
      "B"   recovery at default, P_B(lambda) = exp(-(r + s_gen) T), r = US 5y Treasury
            (local_yield_conversion.xlsx, same dates as the local yield),
      "CDS" s_gen / LGD (s_gen read as a CDS-equivalent spread)."""
    df = pd.read_excel(os.path.join(DATA, "lambda_panel.xlsx"), sheet_name="Panel")
    df = df[df["lambda"].notna()].copy()
    df["Year"] = df["Year"].astype(int)
    df["lambda_A"] = df["lambda"]
    gen = df["Source"].str.startswith("Local")
    ly = pd.read_excel(os.path.join(DATA, "local_yield_conversion.xlsx"), sheet_name="Panel")
    ly = ly[ly["Country"].notna()].copy()
    ly["Year"] = ly["Year"].astype(int)
    r = df[["Country", "Year"]].merge(ly[["Country", "Year", "US 5y Treasury, mean (%)"]],
                                      on=["Country", "Year"], how="left")["US 5y Treasury, mean (%)"].values / 100
    df["r_usd"] = np.where(gen, r, np.nan)
    s = df["Spread (pp)"].values / 100
    df["lambda_B"] = np.where(gen, [lambda_bond_B(si + ri, ri) if g else np.nan for si, ri, g in zip(s, r, gen)], np.nan)
    df["lambda_CDS"] = np.where(gen, s / LGD, np.nan)
    if convention == "B":
        df.loc[gen, "lambda"] = df.loc[gen, "lambda_B"]
    elif convention == "CDS":
        df.loc[gen, "lambda"] = df.loc[gen, "lambda_CDS"]
    elif convention != "A":
        raise ValueError(convention)
    assert df["lambda"].notna().all()
    return df.reset_index(drop=True)


def load_imf_inflation():
    """IMF DataMapper exports (PCPIPCH) added to BoA/Data (now Regression_Deprecated/) on 1 Nov 2026. Country x year."""
    import xlrd
    out = {}
    for f in ["imf-dm-export-20261031.xls", "imf-dm-export-20261031(1).xls"]:
        sh = xlrd.open_workbook(os.path.join(DATA, f), ignore_workbook_corruption=True).sheet_by_index(0)
        years = [int(y) for y in sh.row_values(0)[1:-1]]
        for r in range(2, sh.nrows):
            row = sh.row_values(r)
            if not row[0] or str(row[0]).startswith("©"):
                continue
            out[row[0]] = pd.Series([np.nan if v in ("", "no data") else float(v) for v in row[1:-1]], index=years)
    return pd.DataFrame(out)


# ----------------------------------------------------------------- credit formulas
def lambda_triangle(s):
    """CDS: lambda = s / LGD (s as a decimal, e.g. 0.0193)."""
    return s / LGD


def lambda_bond(s, T=T_BOND, R=REC):
    """Convention A (recovery R paid at maturity T), closed form:
    exp(-T s) = R + (1-R) exp(-T lambda)  =>  lambda = -(1/T) ln[(exp(-T s) - R)/(1 - R)]."""
    x = (np.exp(-T * s) - R) / (1 - R)
    return -np.log(x) / T


def bond_price_B(lam, r, T=T_BOND, R=REC):
    """Convention B (recovery R paid at the default time tau), zero-coupon, face 1:
    P_B = exp(-(r+lam) T) + R lam/(r+lam) (1 - exp(-(r+lam) T))   (lambda_eurobond_accurate.pdf, eq. 4.1)."""
    a = r + lam
    return math.exp(-a * T) + (R * lam / a * (1 - math.exp(-a * T)) if a > 0 else 0.0)


def lambda_bond_B(y, r, T=T_BOND, R=REC, tol=1e-14):
    """Invert P_B(lambda) = exp(-y T) by bisection on [0, 5] (P_B is strictly decreasing when R < exp(-rT)).
    No solution (NaN) if the market price is at or below the recovery R (distressed) or y <= r."""
    P = math.exp(-y * T)
    if P <= R or y <= r:
        return float("nan")
    assert R < math.exp(-r * T), "monotonicity condition R < exp(-rT) fails"
    lo, hi = 0.0, 5.0
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if bond_price_B(mid, r, T, R) > P:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def lgd_eff(r, T=T_BOND, R=REC):
    """Small-spread limit of convention B: z ~ lambda * LGD_eff, LGD_eff = 1 - R (e^{rT} - 1)/(rT)."""
    return 1 - R * (math.exp(r * T) - 1) / (r * T)


# ----------------------------------------------------------------- PCA (FactoMineR convention)
def pca(X):
    """Normalised PCA as FactoMineR::PCA(scale.unit=TRUE).

    Z = (X - mean) / sd, sd with divisor n (not n-1)
    C = Z'Z / n  (correlation matrix)
    C v_k = mu_k v_k, mu_1 >= mu_2 >= ...
    individual scores  F = Z V        (variance of column k = mu_k)
    variable coords    corr(x_j, F_k) = v_jk sqrt(mu_k)
    """
    X = np.asarray(X, float)
    n = X.shape[0]
    mean, sd = X.mean(0), X.std(0, ddof=0)
    Z = (X - mean) / sd
    C = Z.T @ Z / n
    mu, V = np.linalg.eigh(C)
    order = np.argsort(mu)[::-1]
    mu, V = mu[order], V[:, order]
    return dict(mean=mean, sd=sd, Z=Z, C=C, eig=mu, V=V, scores=Z @ V,
                var_coord=V * np.sqrt(mu))


def mp_threshold(n, p):
    """Marchenko-Pastur upper edge for a p x p correlation matrix of n observations."""
    return (1 + math.sqrt(p / n)) ** 2


# ----------------------------------------------------------------- OLS
def ols(y, X):
    """OLS: b = (X'X)^-1 X'y, classical standard errors."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ X.T @ y
    e = y - X @ b
    s2 = e @ e / (n - k)
    tss = ((y - y.mean()) ** 2).sum()
    return dict(b=b, e=e, fitted=X @ b, sigma=math.sqrt(s2), XtX_inv=XtX_inv,
                se=np.sqrt(np.diag(s2 * XtX_inv)), n=n, k=k,
                r2=1 - (e @ e) / tss, r2_adj=1 - (e @ e / (n - k)) / (tss / (n - 1)),
                F=((tss - e @ e) / (k - 1)) / (e @ e / (n - k)))


def cluster_se(X, e, groups, XtX_inv):
    """Cluster-robust (CR1) standard errors:
    V = c (X'X)^-1 [sum_g (X_g' e_g)(X_g' e_g)'] (X'X)^-1,
    c = G/(G-1) * (n-1)/(n-k)  (Stata-type small-sample correction)."""
    X = np.asarray(X, float)
    groups = np.asarray(groups)
    n, k = X.shape
    labels = np.unique(groups)
    G = len(labels)
    meat = np.zeros((k, k))
    for g in labels:
        m = groups == g
        sg = X[m].T @ e[m]
        meat += np.outer(sg, sg)
    c = G / (G - 1) * (n - 1) / (n - k)
    return np.sqrt(np.diag(c * XtX_inv @ meat @ XtX_inv))


def vif(X):
    """VIF_j = 1 / (1 - R_j^2), R_j^2 from regressing column j on the others (+ constant).
    X without the constant column."""
    X = np.asarray(X, float)
    out = []
    for j in range(X.shape[1]):
        others = np.c_[np.ones(len(X)), np.delete(X, j, axis=1)]
        out.append(1 / (1 - ols(X[:, j], others)["r2"]))
    return np.array(out)


def loco(d, K=K_MAIN, vix=True):
    """Leave-one-country-out: refit without each country, predict its years.
    Benchmark = mean log lambda of the other countries."""
    X, names = design(d, K, vix)
    y = d["log_lambda"].values
    pred, bench, rows = np.empty(len(d)), np.empty(len(d)), []
    for c in d.Country.unique():
        o = (d.Country == c).values
        f = ols(y[~o], X[~o])
        pred[o], bench[o] = X[o] @ f["b"], y[~o].mean()
        rows.append(dict(country_left_out=c, years=int(o.sum()),
                         rmse_log=np.sqrt(np.mean((y[o] - pred[o]) ** 2)),
                         rmse_log_benchmark=np.sqrt(np.mean((y[o] - bench[o]) ** 2)),
                         mean_lambda_obs=d.loc[o, "lambda"].mean(), mean_lambda_pred=np.exp(pred[o]).mean(),
                         **{f"b_{n_}": b for n_, b in zip(names, f["b"])}))
    tab = pd.DataFrame(rows)
    tab["ratio_pred_obs"] = tab.mean_lambda_pred / tab.mean_lambda_obs
    return tab, pred, bench, np.sqrt(np.mean((y - pred) ** 2)), np.sqrt(np.mean((y - bench) ** 2))


# ----------------------------------------------------------------- Student t without scipy
def _betacf(a, b, x, itmax=300, eps=3e-15):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, itmax + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c; c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c; c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < eps:
            break
    return h


def betainc(a, b, x):
    """Regularised incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                  + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return bt * _betacf(a, b, x) / a
    return 1 - bt * _betacf(b, a, 1 - x) / b


def t_pvalue(t, df):
    """Two-sided p value: P(|T_df| > |t|) = I_{df/(df+t^2)}(df/2, 1/2)."""
    return betainc(df / 2, 0.5, df / (df + t * t))


def t_quantile(p_upper, df):
    """q such that P(T_df > q) = p_upper (bisection)."""
    lo, hi = 0.0, 60.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_pvalue(mid, df) / 2 > p_upper:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ----------------------------------------------------------------- reproduction checks
_CHECKS = []


def check(name, mine, theirs, tol, source):
    """Compare a recomputed quantity with the value stored in an existing file."""
    mine, theirs = np.atleast_1d(np.asarray(mine, float)), np.atleast_1d(np.asarray(theirs, float))
    diff = float(np.nanmax(np.abs(mine - theirs)))
    ok = diff <= tol
    _CHECKS.append(dict(check=name, source=source, n_values=len(mine),
                        max_abs_diff=diff, tolerance=tol, result="MATCH" if ok else "DIFFERS"))
    print(f"  [{'MATCH' if ok else 'DIFFERS'}] {name}: max |diff| = {diff:.3g} (tol {tol:g}) vs {source}")
    return ok


def save_checks(filename):
    pd.DataFrame(_CHECKS).to_csv(os.path.join(OUT, filename), index=False)
    _CHECKS.clear()


def save(df, filename):
    df.to_csv(os.path.join(OUT, filename), index=False)
    print(f"  -> results/{filename}")


# ----------------------------------------------------------------- panel used by the regression
def align_signs(scores, reference):
    """PCA axes have arbitrary sign. Flip each axis to agree with a reference (R output)."""
    s = np.asarray(scores, float).copy()
    flips = []
    for k in range(reference.shape[1]):
        f = 1.0 if np.corrcoef(s[:, k], reference[:, k])[0, 1] >= 0 else -1.0
        s[:, k] *= f
        flips.append(f)
    return s, flips


def build_panel(corrected=True, convention=None, exclude=None):
    """PCA on the 9 macro variables over all country-years, scores + VIX,
    merged with lambda (inner join on Country, Year), as in pca_training_data.R.
    Axis signs are aligned on the R scores (pc_scores_all.csv) so PC1-PC3 keep their reading.
    corrected=False reproduces the R run exactly (Egypt debt/NPL = column-mean fill).
    convention: lambda of the generated rows (default CONVENTION; the R run used "A")."""
    if convention is None:
        convention = CONVENTION if corrected else "A"
    if exclude is None:
        exclude = EXCLUDE if corrected else ()
    macro = load_macro(corrected)
    res = pca(macro[SHORT].values)
    ref = pd.read_csv(os.path.join(REF, "pc_scores_all.csv"))
    ref = macro[["Country", "Year"]].merge(ref, on=["Country", "Year"], how="left")
    sc, flips = align_signs(res["scores"][:, :3], ref[["PC1", "PC2", "PC3"]].values)
    res["V"][:, :3] *= flips
    res["var_coord"][:, :3] *= flips
    scores = macro[["Country", "Year", "VIX"]].copy()
    for k in range(3):
        scores[f"PC{k+1}"] = sc[:, k]
    lam = load_lambda_panel(convention)[["Country", "Year", "Source", "lambda"]]
    train = scores.merge(lam, on=["Country", "Year"], how="inner")
    train["log_lambda"] = np.log(train["lambda"])
    train = train[~train.Country.isin(exclude)]
    train = train.sort_values(["Country", "Year"]).reset_index(drop=True)
    return macro, res, scores, train, flips


def design(df, K=K_MAIN, vix=True):
    cols = [f"PC{k+1}" for k in range(K)] + (["VIX"] if vix else [])
    return np.c_[np.ones(len(df)), df[cols].values], ["(Intercept)"] + cols
