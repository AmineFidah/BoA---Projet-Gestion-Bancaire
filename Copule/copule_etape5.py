# Step 5 of the pipeline: one-factor Gaussian copula, defaults and FX linked to M
#
#   DR_i(M)   = Phi((Phi^-1(PD_i) + sqrt(rho) M) / sqrt(1 - rho))      (Vasicek)
#   d_i(M)    = 1 - (1 - J_i) exp(-delta_i - sigma_i phi M)             (FX vs MAD)
#   LGD_i(M)  = min(1, LGD (1 + omega_i d_i(M)^+))
#   L_i(M)    = EAD_i LGD_i(M) DR_i(M),   L(M) = sum_i L_i(M)
#   EL_i, VaR, ES, C_i, EC_i = C_i - EL_i by Riemann sums on a grid of m (no Monte Carlo)
#
# Files needed (paths relative to the repo root):
#   Docs/model_summary.xlsx                 sheet "Predictions 2025": lambda, lambda high (step 4)
#   Copule/fx_usd_monthly_raw.csv           month-end USD/XXX and EURUSD closes (Yahoo Finance), 2020-11 to 2026-10
#   Copule/fx_usd_annual_worldbank.csv      annual official USD/AOA and USD/MAD (World Bank PA.NUS.FCRF)
# Outputs:
#   Copule/copule_resultats.xlsx            inputs, capital, scenarios, grid, validation
#   Copule/copule_pertes.png                L(m) with VaR/ES, and EC_i by country
#
# Run from the repo root:  python Copule/copule_etape5.py

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Copule"

# 1. Fixed hypotheses (pipeline section 10) -----------------------------------
LGD = 0.60
RHO = 0.12            # reference configuration, used for EC
RHO_STRESS = 0.24     # "crise + devaluation"
PHI = 0.5             # share of FX moves explained by M
J_DEVAL = 0.50        # CFA 1994 reference
OMEGA_DEFAULT = 0.30  # share of FX loans, no FSI data yet
ALPHA = 0.99
EAD_DEFAULT = 1000.0  # MAD millions, same for every country until exposures are collected
FX_WINDOW_END = "2026-10"
FX_WINDOW_MONTHS = 60
CFA_PER_EUR = 655.957  # XOF and XAF
DJF_PER_USD = 177.721
MAD_EUR_WEIGHT = 0.60  # MAD basket: 60% EUR, 40% USD

# 2. Country universe (selection_pays_BoA.pdf) --------------------------------
# name in model_summary, currency, regime, BoA presence
UNIVERSE = [
    ("Côte d'Ivoire",    "XOF", "pegged",   "present"),
    ("Senegal",          "XOF", "pegged",   "present"),
    ("Benin",            "XOF", "pegged",   "present"),
    ("Burkina Faso",     "XOF", "pegged",   "present"),
    ("Mali",             "XOF", "pegged",   "present"),
    ("Cameroon",         "XAF", "pegged",   "entry"),
    ("Gabon",            "XAF", "pegged",   "present"),
    ("Congo, Rep.",      "XAF", "pegged",   "present"),
    ("Djibouti",         "DJF", "pegged",   "present"),
    ("Kenya",            "KES", "floating", "present"),
    ("Ethiopia",         "ETB", "floating", "present"),
    ("Rwanda",           "RWF", "floating", "present"),
    ("Uganda",           "UGX", "floating", "present"),
    ("Tanzania",         "TZS", "floating", "present"),
    ("Madagascar",       "MGA", "floating", "present"),
    ("Congo, Dem. Rep.", "CDF", "floating", "present"),
    ("Ghana",            "GHS", "floating", "present"),
    ("Nigeria",          "NGN", "floating", "entry"),
    ("Zambia",           "ZMW", "floating", "entry"),
    ("Angola",           "AOA", "floating", "entry"),
    ("South Africa",     "ZAR", "floating", "entry"),
    ("Tunisia",          "TND", "floating", "entry"),
]

# 3. Scenarios (pipeline section 7.2) ------------------------------------------
# name, m_s, rho, devaluation of pegged currencies, prudent PD for countries without observed lambda
SCENARIOS = [
    ("Central",              0.00, RHO,        False, False),
    ("Ralentissement",       1.28, RHO,        False, False),
    ("Crise severe",         2.33, RHO,        False, False),
    ("Crise + devaluation",  2.33, RHO_STRESS, True,  False),
    ("PD prudentes",         2.33, RHO,        False, True),
]


# 4. Model functions ------------------------------------------------------------
def default_rate(pd_, m, rho):
    """Vasicek conditional default rate DR_i(M)."""
    return norm.cdf((norm.ppf(pd_) + np.sqrt(rho) * m) / np.sqrt(1.0 - rho))


def depreciation(m, delta, sigma, jump=0.0):
    """Depreciation of the local currency against MAD, d_i(M)."""
    return 1.0 - (1.0 - jump) * np.exp(-delta - sigma * PHI * m)


def lgd_fx(d, omega):
    """LGD raised by the FX channel on foreign-currency borrowers."""
    return np.minimum(1.0, LGD * (1.0 + omega * np.maximum(d, 0.0)))


def loss(ead, pd_, m, rho, delta, sigma, omega, jump=0.0):
    d = depreciation(m, delta, sigma, jump)
    return ead * lgd_fx(d, omega) * default_rate(pd_, m, rho)


# 5. Inputs ---------------------------------------------------------------------
def load_pd():
    raw = pd.read_excel(ROOT / "Docs" / "model_summary.xlsx",
                        sheet_name="Predictions 2025", header=3)
    raw = raw[raw["Country"].notna()].set_index("Country")
    lam_obs = pd.to_numeric(raw["Observed λ 2025"], errors="coerce")
    lam_pred = pd.to_numeric(raw["Predicted λ"])
    lam_high = pd.to_numeric(raw["λ high (90%)"])
    # observed lambda (CDS or generated from local yields) wins over the regression
    lam = lam_obs.fillna(lam_pred)
    out = pd.DataFrame({
        "lambda": lam,
        "lambda source": np.where(lam_obs.notna(), "observed 2025", "regression 2025"),
        "lambda high": np.where(lam_obs.notna(), lam, lam_high),
    })
    out["PD"] = 1.0 - np.exp(-out["lambda"])
    out["PD high"] = 1.0 - np.exp(-out["lambda high"])
    return out


def load_fx():
    """delta_i, sigma_i of the local currency against MAD, annualised log changes."""
    m = pd.read_csv(OUT / "fx_usd_monthly_raw.csv", index_col="Month")
    m = m.loc[:FX_WINDOW_END].tail(FX_WINDOW_MONTHS + 1).copy()
    # Yahoo USDMAD is too noisy (EURMAD vol of 33% a year on daily data): rebuild the MAD from
    # its basket, value in USD proportional to 0.6 EURUSD / EURUSD_0 + 0.4. Only log changes matter.
    m["USDMAD"] = 1.0 / (MAD_EUR_WEIGHT * m["EURUSD"] / m["EURUSD"].iloc[0] + 1.0 - MAD_EUR_WEIGHT)
    # Yahoo quotes of pegged currencies drift from the peg by up to 17%: use the official parities
    m["USDXOF"] = m["USDXAF"] = CFA_PER_EUR / m["EURUSD"]
    m["USDDJF"] = DJF_PER_USD
    rows = {}
    for cur in sorted({u[1] for u in UNIVERSE}):
        col = "USD" + cur
        if col in m and m[col].notna().sum() == len(m):
            # MAD per unit of local currency = USDMAD / USDXXX; r < 0 is a depreciation
            r = np.log(m["USDMAD"] / m[col]).diff().dropna()
            src = {"XOF": "EUR peg", "XAF": "EUR peg", "DJF": "USD peg"}.get(cur, "Yahoo Finance")
            rows[cur] = (-12 * r.mean(), np.sqrt(12) * r.std(ddof=1), len(r),
                         f"monthly {m.index[0]}..{m.index[-1]}, {src}")
    # Kwanza: no monthly series, annual official rates 2020-2025 (World Bank, MAD from the same source)
    a = pd.read_csv(OUT / "fx_usd_annual_worldbank.csv", index_col="Year").loc[2020:2025]
    r = np.log(a["USDMAD"] / a["USDAOA"]).diff().dropna()
    rows["AOA"] = (-r.mean(), r.std(ddof=1), len(r), "annual 2020..2025, World Bank")
    return pd.DataFrame(rows, index=["delta", "sigma", "n obs", "FX source"]).T


def build_inputs():
    pds, fx = load_pd(), load_fx()
    rows = []
    for name, cur, regime, boa in UNIVERSE:
        rows.append({"Country": name, "Currency": cur, "Regime": regime, "BoA": boa,
                     "EAD (MAD m)": EAD_DEFAULT, "omega": OMEGA_DEFAULT,
                     **pds.loc[name].to_dict(), **fx.loc[cur].to_dict()})
    df = pd.DataFrame(rows).set_index("Country")
    df[["delta", "sigma"]] = df[["delta", "sigma"]].astype(float)
    df["d(0) = 1 - exp(-delta)"] = 1.0 - np.exp(-df["delta"])
    return df


# 6. Capital in the reference configuration (rho = 0.12, J = 0) ---------------
def grid_weights(lo, hi, n):
    """Points and trapezoid weights for int f(m) phi(m) dm on [lo, hi]."""
    m = np.linspace(lo, hi, n)
    w = norm.pdf(m) * (m[1] - m[0])
    w[[0, -1]] /= 2
    return m, w


def capital(inp):
    args = (inp["EAD (MAD m)"].values[:, None], inp["PD"].values[:, None])
    fx = (inp["delta"].values[:, None], inp["sigma"].values[:, None], inp["omega"].values[:, None])

    m_all, w_all = grid_weights(-8.0, 8.0, 16001)
    L_all = loss(*args, m_all[None, :], RHO, *fx)            # countries x grid
    EL = L_all @ w_all

    q = norm.ppf(ALPHA)
    m_tail, w_tail = grid_weights(q, 8.0, 8001)
    L_tail = loss(*args, m_tail[None, :], RHO, *fx)
    C = L_tail @ w_tail / (1.0 - ALPHA)                       # contribution to ES

    var_i = loss(*args, np.array([[q]]), RHO, *fx)[:, 0]
    cap = pd.DataFrame({"EL": EL, "L_i(VaR point)": var_i, "C_i (ES contrib.)": C,
                        "EC_i = C_i - EL_i": C - EL}, index=inp.index)
    cap["EC / EAD"] = cap["EC_i = C_i - EL_i"] / inp["EAD (MAD m)"]
    cap["EL / EAD"] = cap["EL"] / inp["EAD (MAD m)"]
    totals = {"q = Phi^-1(alpha)": q, "EL total": EL.sum(), "VaR 99%": var_i.sum(),
              "ES 99%": C.sum(), "EC total = ES - EL": C.sum() - EL.sum()}

    # grid output (coarser) for plots and for anyone rebuilding the integrals in Excel
    step = 100
    grid = pd.DataFrame(L_all[:, ::step].T, columns=inp.index, index=m_all[::step])
    grid.index.name = "m"
    grid.insert(0, "phi(m)", norm.pdf(grid.index))
    grid["L(m) total"] = grid[inp.index].sum(axis=1)

    checks = pd.DataFrame({
        "PD": inp["PD"],
        "E[DR(M)] on grid": default_rate(inp["PD"].values[:, None], m_all[None, :], RHO) @ w_all,
        "d(0) model": depreciation(0.0, inp["delta"], inp["sigma"]),
        "1 - exp(-delta)": inp["d(0) = 1 - exp(-delta)"],
    })
    checks["DR gap"] = checks["E[DR(M)] on grid"] - checks["PD"]
    checks["d(0) gap"] = checks["d(0) model"] - checks["1 - exp(-delta)"]
    return cap, totals, grid, checks


# 7. Scenarios ------------------------------------------------------------------
def scenarios(inp, cap):
    rows = []
    pegged = (inp["Regime"] == "pegged").values
    has_obs = (inp["lambda source"] == "observed 2025").values
    for name, m, rho, deval, prudent in SCENARIOS:
        pd_s = np.where(prudent & ~has_obs, inp["PD high"], inp["PD"])
        jump = np.where(deval & pegged, J_DEVAL, 0.0)
        d = depreciation(m, inp["delta"].values, inp["sigma"].values, jump)
        lgd = lgd_fx(d, inp["omega"].values)
        if name == "Central":
            # pipeline 7.2: expected losses, FX at M = 0
            dr = inp["PD"].values
            L = cap["EL"].values
        else:
            dr = default_rate(pd_s, m, rho)
            L = inp["EAD (MAD m)"].values * lgd * dr
        for i, c in enumerate(inp.index):
            rows.append({"Scenario": name, "m_s": m, "rho": rho, "Country": c,
                         "PD used": pd_s[i], "J": jump[i], "DR_i(m_s)": dr[i],
                         "d_i(m_s)": d[i], "LGD_i(m_s)": lgd[i], "L_i(m_s)": L[i],
                         "L / EC": L[i] / cap["EC_i = C_i - EL_i"].iloc[i]})
    long = pd.DataFrame(rows)
    total = long.groupby("Scenario", sort=False).agg(
        m_s=("m_s", "first"), rho=("rho", "first"), **{"L(m_s) total": ("L_i(m_s)", "sum")})
    total["EC total"] = cap["EC_i = C_i - EL_i"].sum()
    return long, total


# 8. Outputs ----------------------------------------------------------------------
def notes():
    return pd.DataFrame({"Notes": [
        "Step 5 of pipeline_BoA_3.pdf: one-factor Gaussian copula (Vasicek) for defaults, FX vs MAD tied to the same factor M.",
        f"Fixed hypotheses: LGD = {LGD}, rho = {RHO} ({RHO_STRESS} in 'Crise + devaluation'), phi = {PHI}, "
        f"J = {J_DEVAL} for pegged regimes in the devaluation scenario, omega = {OMEGA_DEFAULT}, alpha = {ALPHA}.",
        f"EAD = {EAD_DEFAULT:.0f} MAD m for every country (placeholder). EL, EC and L are proportional to EAD, so RAROC does not depend on it.",
        "PD: observed lambda 2025 when available (South Africa: CDS; Kenya, Uganda: generated from local yields), "
        "otherwise the step-4 regression (Docs/model_summary.xlsx). PD prudentes: lambda high for the others.",
        f"delta, sigma: annualised mean and std of monthly log changes of MAD per local unit, {FX_WINDOW_MONTHS} months to "
        f"{FX_WINDOW_END}, cross rates through USD. Monthly level = median of daily Yahoo Finance closes "
        "(robust to bad ticks; averaging lowers sigma a little). Bank Al-Maghrib reference rates should replace them.",
        f"MAD rebuilt from its basket ({MAD_EUR_WEIGHT:.0%} EUR / {1 - MAD_EUR_WEIGHT:.0%} USD) with EURUSD: the Yahoo USDMAD "
        "series is too noisy. Moves inside the +/-5% band are ignored.",
        "Angola: no monthly series available, annual official rates 2020-2025 (World Bank PA.NUS.FCRF), 5 changes only.",
        f"Pegged currencies use the official parities ({CFA_PER_EUR} XOF/XAF per EUR with Yahoo EURUSD, {DJF_PER_USD} DJF per USD): "
        "Yahoo quotes of XOF drift up to 17% from the peg.",
        "Djibouti (DJF) is pegged to USD: its moves against MAD come only from the MAD basket (60% EUR / 40% USD).",
        "Pegged regimes keep their measured sigma (small, the MAD basket moves against EUR and USD) instead of sigma = 0.",
        "EC_i is computed once, rho = 0.12 and J = 0, then kept fixed in every scenario.",
        "Integrals: trapezoid rule on m in [-8, 8], step 0.001; tail integral on [Phi^-1(0.99), 8].",
        "Central scenario: L_i = EL_i and d_i = d_i(0), as in pipeline section 7.2.",
        "For step 6 (Pi_i(M) = Pi_loc (1 - d_i(M))) use column d_i(m_s) of the Scenarios sheet.",
    ]})


def plot(grid, cap, totals, inp):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5))
    g = grid.loc[-3:4]
    a1.plot(g.index, g["L(m) total"], color="#1f3a93")
    q = totals["q = Phi^-1(alpha)"]
    a1.axvline(q, color="#c0392b", ls="--", lw=1)
    a1.axhline(totals["VaR 99%"], color="#c0392b", ls=":", lw=1)
    a1.axhline(totals["ES 99%"], color="#7f8c8d", ls=":", lw=1)
    a1.text(q + 0.05, g["L(m) total"].min(), "m = Phi^-1(99%)", color="#c0392b", fontsize=8)
    a1.text(-2.9, totals["VaR 99%"], f"VaR 99% = {totals['VaR 99%']:.0f}", va="bottom", fontsize=8)
    a1.text(-2.9, totals["ES 99%"], f"ES 99% = {totals['ES 99%']:.0f}", va="bottom", fontsize=8)
    a1.set(xlabel="Facteur commun m", ylabel="Perte totale L(m), MAD m",
           title="Perte du portefeuille selon la conjoncture")

    ec = (cap["EC / EAD"] * 100).sort_values()
    colors = ["#e67e22" if inp.loc[c, "Regime"] == "pegged" else "#1f3a93" for c in ec.index]
    a2.barh(ec.index, ec.values, color=colors)
    a2.set(xlabel="EC_i / EAD_i (%)", title="Capital économique par pays (orange : régime ancré)")
    a2.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "copule_pertes.png", dpi=150)


def main():
    inp = build_inputs()
    cap, totals, grid, checks = capital(inp)
    long, total = scenarios(inp, cap)
    wide = long.pivot(index="Country", columns="Scenario", values="L_i(m_s)")[[s[0] for s in SCENARIOS]]
    wide = wide.loc[inp.index]

    with pd.ExcelWriter(OUT / "copule_resultats.xlsx") as xw:
        notes().to_excel(xw, sheet_name="Notes", index=False)
        inp.to_excel(xw, sheet_name="Inputs")
        cap.join(inp[["PD", "Regime"]]).sort_values("EC / EAD").to_excel(xw, sheet_name="Capital")
        pd.Series(totals, name="value").to_excel(xw, sheet_name="Portfolio")
        long.to_excel(xw, sheet_name="Scenarios", index=False)
        wide.to_excel(xw, sheet_name="Losses by scenario")
        total.to_excel(xw, sheet_name="Scenario totals")
        grid.to_excel(xw, sheet_name="Grid L(m)")
        checks.to_excel(xw, sheet_name="Validation")
    plot(grid, cap, totals, inp)

    pd.set_option("display.width", 200)
    print(inp[["Currency", "lambda source", "PD", "PD high", "delta", "sigma"]].round(4))
    print(cap.round(2))
    print(pd.Series(totals).round(2))
    print(total.round(1))
    print("max |E[DR] - PD| =", f"{checks['DR gap'].abs().max():.2e}",
          "| max |d(0) gap| =", f"{checks['d(0) gap'].abs().max():.2e}",
          "| sum C_i - ES =", f"{cap['C_i (ES contrib.)'].sum() - totals['ES 99%']:.2e}")


if __name__ == "__main__":
    main()
