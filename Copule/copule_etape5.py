# Step 5.1 of the pipeline: one-factor Gaussian copula for defaults (no FX channel)
#
#   DR_i(M)   = Phi((Phi^-1(PD_i) + sqrt(rho) M) / sqrt(1 - rho))      (Vasicek)
#   L_i(M)    = EAD_i LGD DR_i(M),   L(M) = sum_i L_i(M)                (LGD constant)
#   EL_i, VaR, ES, C_i, EC_i = C_i - EL_i by Riemann sums on a grid of m (no Monte Carlo)
#
# Files needed (paths relative to the repo root):
#   Docs/model_summary.xlsx                 sheet "Predictions 2025": lambda, lambda high (step 4)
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
RHO_STRESS = 0.24     # stressed correlation
ALPHA = 0.99
EAD_DEFAULT = 1000.0  # MAD millions, same for every country until exposures are collected

# 2. Country universe (selection_pays_BoA.pdf) --------------------------------
# name in model_summary, BoA presence
UNIVERSE = [
    ("Côte d'Ivoire",    "present"),
    ("Senegal",          "present"),
    ("Benin",            "present"),
    ("Burkina Faso",     "present"),
    ("Mali",             "present"),
    ("Cameroon",         "entry"),
    ("Gabon",            "present"),
    ("Congo, Rep.",      "present"),
    ("Djibouti",         "present"),
    ("Kenya",            "present"),
    ("Ethiopia",         "present"),
    ("Rwanda",           "present"),
    ("Uganda",           "present"),
    ("Tanzania",         "present"),
    ("Madagascar",       "present"),
    ("Congo, Dem. Rep.", "present"),
    ("Ghana",            "present"),
    ("Nigeria",          "entry"),
    ("Zambia",           "entry"),
    ("Angola",           "entry"),
    ("South Africa",     "entry"),
    ("Tunisia",          "entry"),
]

# 3. Scenarios (pipeline section 7.2, without the FX parameters) ---------------
# name, m_s, rho, prudent PD for countries without observed lambda
SCENARIOS = [
    ("Central",              0.00, RHO,        False),
    ("Ralentissement",       1.28, RHO,        False),
    ("Crise severe",         2.33, RHO,        False),
    ("Crise + rho 0.24",     2.33, RHO_STRESS, False),
    ("PD prudentes",         2.33, RHO,        True),
]


# 4. Model functions ------------------------------------------------------------
def default_rate(pd_, m, rho):
    """Vasicek conditional default rate DR_i(M)."""
    return norm.cdf((norm.ppf(pd_) + np.sqrt(rho) * m) / np.sqrt(1.0 - rho))


def loss(ead, pd_, m, rho):
    return ead * LGD * default_rate(pd_, m, rho)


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


def build_inputs():
    pds = load_pd()
    rows = []
    for name, boa in UNIVERSE:
        rows.append({"Country": name, "BoA": boa, "EAD (MAD m)": EAD_DEFAULT,
                     **pds.loc[name].to_dict()})
    return pd.DataFrame(rows).set_index("Country")


# 6. Capital in the reference configuration (rho = 0.12) -----------------------
def grid_weights(lo, hi, n):
    """Points and trapezoid weights for int f(m) phi(m) dm on [lo, hi]."""
    m = np.linspace(lo, hi, n)
    w = norm.pdf(m) * (m[1] - m[0])
    w[[0, -1]] /= 2
    return m, w


def capital(inp):
    args = (inp["EAD (MAD m)"].values[:, None], inp["PD"].values[:, None])

    m_all, w_all = grid_weights(-8.0, 8.0, 16001)
    L_all = loss(*args, m_all[None, :], RHO)                  # countries x grid
    EL = L_all @ w_all

    q = norm.ppf(ALPHA)
    m_tail, w_tail = grid_weights(q, 8.0, 8001)
    L_tail = loss(*args, m_tail[None, :], RHO)
    C = L_tail @ w_tail / (1.0 - ALPHA)                       # contribution to ES

    var_i = loss(*args, np.array([[q]]), RHO)[:, 0]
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
    })
    checks["DR gap"] = checks["E[DR(M)] on grid"] - checks["PD"]
    return cap, totals, grid, checks


# 7. Scenarios ------------------------------------------------------------------
def scenarios(inp, cap):
    rows = []
    has_obs = (inp["lambda source"] == "observed 2025").values
    for name, m, rho, prudent in SCENARIOS:
        pd_s = np.where(prudent & ~has_obs, inp["PD high"], inp["PD"])
        if name == "Central":
            # pipeline 7.2: expected losses
            dr = inp["PD"].values
            L = cap["EL"].values
        else:
            dr = default_rate(pd_s, m, rho)
            L = inp["EAD (MAD m)"].values * LGD * dr
        for i, c in enumerate(inp.index):
            rows.append({"Scenario": name, "m_s": m, "rho": rho, "Country": c,
                         "PD used": pd_s[i], "DR_i(m_s)": dr[i], "L_i(m_s)": L[i],
                         "L / EC": L[i] / cap["EC_i = C_i - EL_i"].iloc[i]})
    long = pd.DataFrame(rows)
    total = long.groupby("Scenario", sort=False).agg(
        m_s=("m_s", "first"), rho=("rho", "first"), **{"L(m_s) total": ("L_i(m_s)", "sum")})
    total["EC total"] = cap["EC_i = C_i - EL_i"].sum()
    return long, total


# 8. Outputs ----------------------------------------------------------------------
def notes():
    return pd.DataFrame({"Notes": [
        "Step 5.1 of pipeline_BoA_3.pdf: one-factor Gaussian copula (Vasicek) for defaults. The FX channel (5.2) is not included.",
        f"Fixed hypotheses: LGD = {LGD} (constant), rho = {RHO} ({RHO_STRESS} in the stressed-correlation scenario), alpha = {ALPHA}.",
        f"EAD = {EAD_DEFAULT:.0f} MAD m for every country (placeholder). EL, EC and L are proportional to EAD, so RAROC does not depend on it.",
        "PD: observed lambda 2025 when available (South Africa: CDS; Kenya, Uganda: generated from local yields), "
        "otherwise the step-4 regression (Docs/model_summary.xlsx). PD prudentes: lambda high for the others.",
        "EC_i is computed once, rho = 0.12, then kept fixed in every scenario.",
        "Integrals: trapezoid rule on m in [-8, 8], step 0.001; tail integral on [Phi^-1(0.99), 8].",
        "Central scenario: L_i = EL_i, as in pipeline section 7.2.",
    ]})


def plot(grid, cap, totals):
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
    a2.barh(ec.index, ec.values, color="#1f3a93")
    a2.set(xlabel="EC_i / EAD_i (%)", title="Capital économique par pays")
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
        cap.join(inp[["PD"]]).sort_values("EC / EAD").to_excel(xw, sheet_name="Capital")
        pd.Series(totals, name="value").to_excel(xw, sheet_name="Portfolio")
        long.to_excel(xw, sheet_name="Scenarios", index=False)
        wide.to_excel(xw, sheet_name="Losses by scenario")
        total.to_excel(xw, sheet_name="Scenario totals")
        grid.to_excel(xw, sheet_name="Grid L(m)")
        checks.to_excel(xw, sheet_name="Validation")
    plot(grid, cap, totals)

    pd.set_option("display.width", 200)
    print(inp[["lambda source", "PD", "PD high"]].round(4))
    print(cap.round(2))
    print(pd.Series(totals).round(2))
    print(total.round(1))
    print("max |E[DR] - PD| =", f"{checks['DR gap'].abs().max():.2e}",
          "| sum C_i - ES =", f"{cap['C_i (ES contrib.)'].sum() - totals['ES 99%']:.2e}")


if __name__ == "__main__":
    main()
