"""Step 1: rebuild the dependent variable lambda from the raw workbooks.

(d) Generated rows converted with convention B (recovery at default,
    Docs/lambda_eurobond_accurate.pdf), checked against the numerical table of that note.
(c) Retry with the files added on 1 Nov 2026 (IMF inflation exports, FRED DGS5):
    recompute the inputs of local_yield_conversion.xlsx and the similarity screen.

(a) South Africa, Egypt: CDS annual level = sqrt(min * max) of the year
    (CDS_year_end_spreads.xlsx, sheet 'Year-end data'), lambda = s / LGD.
    Egypt 2020-2021: linear interpolation of log level between 2019 and 2022.
(b) Kenya, Uganda: s_gen = alpha + beta * z, lambda from the exact bond formula,
    with z from local_yield_conversion.xlsx (sheet 'Panel').
Each result is compared with lambda_panel.xlsx, the file read by pca_training_data.R.
"""
import os
import numpy as np
import pandas as pd
import lib

print("=" * 70, "\nSTEP 1 - dependent variable lambda\n" + "=" * 70)
panel = lib.load_lambda_panel("A")   # values as stored in lambda_panel.xlsx
P = panel.set_index(["Country", "Year"])

# ---------------------------------------------------------------- (a) CDS
ye = pd.read_excel(os.path.join(lib.DATA, "CDS_year_end_spreads.xlsx"), sheet_name="Year-end data")
ye = ye[ye["Country"].notna()].copy()
ye["Year"] = ye["Year"].astype(int)
first_year = ye.groupby("Country")["Year"].transform("min")
# full calendar year needed: drop each series' first (partial) year, 2026, and non-usable years
full = (ye["Year"] != first_year) & (ye["Year"] != 2026) & (ye["Usable year-end?"] == "Yes")
cds = ye[full][["Country", "Year", "Year-end CDS (bp)", "Year min (bp)", "Year max (bp)"]].copy()
cds["s_mid_bp"] = np.sqrt(cds["Year min (bp)"] * cds["Year max (bp)"])
cds["method"] = "CDS (geometric midpoint)"

# Egypt 2020-2021: log-linear interpolation between 2019 and 2022
eg = cds[cds.Country == "Egypt"].set_index("Year")["s_mid_bp"]
interp = []
for t in (2020, 2021):
    ls = np.log(eg[2019]) + (t - 2019) / 3 * (np.log(eg[2022]) - np.log(eg[2019]))
    interp.append(dict(Country="Egypt", Year=t, s_mid_bp=np.exp(ls), method="CDS (interpolated)"))
cds = pd.concat([cds, pd.DataFrame(interp)], ignore_index=True)
cds["lambda"] = lib.lambda_triangle(cds["s_mid_bp"] / 1e4)
cds["lambda_if_year_end_quote"] = lib.lambda_triangle(cds["Year-end CDS (bp)"] / 1e4)
cds = cds.sort_values(["Country", "Year"]).reset_index(drop=True)

print("\n(a) CDS countries:", cds.groupby("Country").size().to_dict())
key = list(zip(cds.Country, cds.Year))
lib.check("CDS annual level sqrt(min*max), pp", cds["s_mid_bp"] / 100,
          [P.loc[k, "Spread (pp)"] for k in key], 1e-6, "lambda_panel.xlsx Panel 'Spread (pp)'")
lib.check("CDS lambda = s/LGD", cds["lambda"], [P.loc[k, "lambda"] for k in key], 1e-9,
          "lambda_panel.xlsx Panel 'lambda'")
print("  Egypt interpolated levels (bp):", cds.loc[cds.method == "CDS (interpolated)", "s_mid_bp"].round(2).tolist())

# ---------------------------------------------------------------- (b) generated
ly = pd.read_excel(os.path.join(lib.DATA, "local_yield_conversion.xlsx"), sheet_name="Panel")
ly = ly[ly["Country"].isin(["Kenya", "Uganda"]) & (ly["Full year?"] == "Yes")].copy()
ly["Year"] = ly["Year"].astype(int)
ly = ly.rename(columns={"Spread z, additive (pp)": "z_workbook",
                        "Expected US inflation, proxy (%)": "piUS_proxy"})
ly["s_gen_from_workbook_z"] = lib.ALPHA + lib.BETA * ly["z_workbook"]
key = list(zip(ly.Country, ly.Year))
ly["s_gen_panel"] = [P.loc[k, "Spread (pp)"] for k in key]
ly["lambda_panel"] = [P.loc[k, "lambda"] for k in key]

print("\n(b) Generated countries:", ly.groupby("Country").size().to_dict())
lib.check("lambda = exact bond formula of the panel's s_gen", lib.lambda_bond(ly["s_gen_panel"] / 100),
          ly["lambda_panel"], 1e-9, "lambda_panel.xlsx Panel 'lambda'")
lib.check("s_gen = 0.826 + 0.441 z (z from local_yield_conversion.xlsx)", ly["s_gen_from_workbook_z"],
          ly["s_gen_panel"], 0.01, "lambda_panel.xlsx Panel 'Spread (pp)'")

# What z did the panel use?  z_used = (s_gen - alpha)/beta ; shift = z_used - z_workbook
ly["z_used"] = (ly["s_gen_panel"] - lib.ALPHA) / lib.BETA
ly["z_shift"] = ly["z_used"] - ly["z_workbook"]
shift = ly.pivot(index="Year", columns="Country", values="z_shift")
shift["gap Kenya-Uganda"] = shift["Kenya"] - shift["Uganda"]
# z = y - r - (pi_loc - pi_US): raising pi_US by d raises z by d
shift["piUS_proxy (IMF adv. econ.)"] = ly.groupby("Year")["piUS_proxy"].first()
shift["piUS implied by panel"] = shift["piUS_proxy (IMF adv. econ.)"] + shift[["Kenya", "Uganda"]].mean(1)
print("\n  Shift z_used - z_workbook by year (same for both countries -> a different US inflation series):")
print(shift.round(3).to_string())
lib.save(shift.reset_index(), "01_generated_z_shift.csv")

# Definition gap: CDS rows use s/LGD, generated rows use the exact bond formula
ly["lambda_if_s_over_LGD"] = lib.lambda_triangle(ly["s_gen_panel"] / 100)
ratio = (ly["lambda_panel"] / ly["lambda_if_s_over_LGD"])
print(f"\n  Generated rows: exact-formula lambda / (s/LGD) = {ratio.min():.3f} to {ratio.max():.3f}"
      f" (mean {ratio.mean():.3f})")

# ---------------------------------------------------------------- (c) retry with IMF + DGS5 files
print("\n(c) Retry with data/imf-dm-export-*.xls and data/DGS5.csv")
infl = lib.load_imf_inflation()
fwd = lambda s, t: s.loc[t + 1:t + 5].mean()
lyall = pd.read_excel(os.path.join(lib.DATA, "local_yield_conversion.xlsx"), sheet_name="Panel")
lyall = lyall[lyall["Country"].notna()].copy()
lyall["Year"] = lyall["Year"].astype(int)
lib.check("expected local inflation = mean IMF inflation t+1..t+5", [fwd(infl[c], y) for c, y in zip(lyall.Country, lyall.Year)],
          lyall["Expected local inflation t+1..t+5 (%)"], 1e-9, "local_yield_conversion.xlsx Panel")
lib.check("US inflation proxy = mean IMF 'Advanced economies' t+1..t+5", [fwd(infl["Advanced economies"], y) for y in lyall.Year],
          lyall["Expected US inflation, proxy (%)"], 1e-9, "local_yield_conversion.xlsx Panel")
d5 = pd.read_csv(os.path.join(lib.DATA, "DGS5.csv"), parse_dates=["observation_date"])
d5["DGS5"] = pd.to_numeric(d5["DGS5"], errors="coerce")
ann = d5.groupby(d5.observation_date.dt.year)["DGS5"].mean()
full_y = lyall[lyall["Full year?"] == "Yes"]
lib.check("US 5y Treasury: full-year DGS5 mean vs mean on local quote dates (full years)", full_y.Year.map(ann),
          full_y["US 5y Treasury, mean (%)"], 0.10, "local_yield_conversion.xlsx Panel")
lib.check("z additive = y - r - (pi_loc - pi_US) inside the workbook",
          lyall["Local 5y yield, median (%)"] - lyall["US 5y Treasury, mean (%)"]
          - (lyall["Expected local inflation t+1..t+5 (%)"] - lyall["Expected US inflation, proxy (%)"]),
          lyall["Spread z, additive (pp)"], 1e-6, "local_yield_conversion.xlsx Panel")
scr = []
for c in ["South Africa", "Kenya", "Uganda", "Egypt", "Nigeria", "Zambia"]:
    s_ = infl[c].loc[2010:2025]
    scr.append(dict(Country=c, mean_inflation=s_.mean(), sd_inflation=s_.std(ddof=1)))
scr = pd.DataFrame(scr)
lib.check("similarity screen: mean inflation 2010-2025 (doc rounds to 0.1)", scr.mean_inflation, [5.0, 6.6, 5.6, 14.1, 15.5, 11.2], 0.051,
          "regression_lambda_CDS.pdf section 5 step 4")
lib.check("similarity screen: sd of inflation 2010-2025 (doc rounds to 0.1)", scr.sd_inflation, [1.1, 2.5, 4.5, 8.1, 6.8, 4.5], 0.051,
          "regression_lambda_CDS.pdf section 5 step 4")
lib.save(scr, "01_similarity_screen.csv")
print("  Still missing to rebuild s_gen: the US expected-inflation series actually used by lambda_panel.xlsx"
      " (implied values in 01_generated_z_shift.csv) and South African local 5y yields (for alpha, beta).")

# ---------------------------------------------------------------- (d) convention B
print("\n(d) Convention B (recovery at default) - Docs/lambda_eurobond_accurate.pdf")
r0, zs = 0.04, [0.01, 0.03, 0.06]
lib.check("pdf table, convention A: lambda for z = 100/300/600 bp (%)", [round(100 * lib.lambda_bond(z), 2) for z in zs],
          [1.70, 5.28, 11.31], 1e-9, "lambda_eurobond_accurate.pdf section 5")
lib.check("pdf table, convention B: lambda for z = 100/300/600 bp (%)", [round(100 * lib.lambda_bond_B(r0 + z, r0), 2) for z in zs],
          [1.83, 5.78, 12.66], 1e-9, "lambda_eurobond_accurate.pdf section 5")
lib.check("pdf: LGD_eff(r = 4%, T = 5, R = 0.4)", round(lib.lgd_eff(r0), 3), 0.557, 1e-9, "lambda_eurobond_accurate.pdf section 4.3")
lib.check("convention B: P_B(lambda_B) = exp(-yT) on the 26 generated rows",
          [lib.bond_price_B(l, r) for l, r in zip(*[lib.load_lambda_panel("B").query("Source.str.startswith('Local')", engine="python")[c] for c in ("lambda_B", "r_usd")])],
          np.exp(-lib.T_BOND * (lib.load_lambda_panel("B").query("Source.str.startswith('Local')", engine="python").eval("`Spread (pp)` / 100 + r_usd"))),
          1e-12, "definition (pdf eq. 4.1)")
gen = lib.load_lambda_panel("B")
gen = gen[gen.Source.str.startswith("Local")][["Country", "Year", "Spread (pp)", "r_usd", "lambda_A", "lambda_B", "lambda_CDS"]].copy()
gen["B_over_A"] = gen.lambda_B / gen.lambda_A
gen["dlog_B_minus_A"] = np.log(gen.lambda_B / gen.lambda_A)
gen["lgd_eff"] = [lib.lgd_eff(r) for r in gen.r_usd]
print(gen.round(4).to_string(index=False))
print("\n  Means by country:")
print(gen.groupby("Country")[["lambda_A", "lambda_B", "lambda_CDS", "dlog_B_minus_A"]].mean().round(4).to_string())
print(f"  B/A from {gen.B_over_A.min():.3f} to {gen.B_over_A.max():.3f}; corr(B/A, r) = {np.corrcoef(gen.B_over_A, gen.r_usd)[0, 1]:.2f}")
lib.save(gen, "01_generated_conventions.csv")

# ---------------------------------------------------------------- outputs
out = pd.concat([
    cds[["Country", "Year", "method", "s_mid_bp", "lambda", "lambda_if_year_end_quote"]]
        .rename(columns={"s_mid_bp": "spread_bp"}),
    ly.assign(method="Generated (local yield, SA mapping)", spread_bp=ly["s_gen_panel"] * 100)
      [["Country", "Year", "method", "spread_bp", "lambda_panel", "lambda_if_s_over_LGD", "z_workbook", "z_used"]]
      .rename(columns={"lambda_panel": "lambda"}),
], ignore_index=True)
lib.save(out, "01_lambda_rebuilt.csv")
lib.save_checks("01_checks.csv")
