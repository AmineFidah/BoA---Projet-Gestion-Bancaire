"""Step 2: explanatory data (Donnees_completes1.xlsx, sheet 'Donnees').

Flags series filled with one value over 2010-2025 (column-mean imputation),
replaces Egypt's debt and NPL by published values (inputs/egypt_debt_npl.csv),
checks the scale of the governance variables and that VIX is common to all countries.
"""
import os
import numpy as np
import pandas as pd
import lib

print("=" * 70, "\nSTEP 2 - explanatory variables\n" + "=" * 70)
m = lib.load_macro(corrected=False)
print(f"  {len(m)} country-years, {m.Country.nunique()} countries, years {m.Year.min()}-{m.Year.max()}")
print("  missing values:", int(m[lib.SHORT + ['VIX']].isna().sum().sum()))

rows = []
for c, g in m.groupby("Country"):
    for v in lib.SHORT:
        if g[v].nunique() == 1:
            rows.append(dict(Country=c, Variable=v, value=g[v].iloc[0]))
const = pd.DataFrame(rows)
print(f"\n  Series constant over all 16 years in Donnees_completes1.xlsx: {len(const)}")
print(const.round(4).to_string(index=False))
print("\n  Common value vs. mean of the other country-years:")
for v, val in const.groupby("Variable")["value"].first().items():
    filled = set(const.loc[const.Variable == v, "Country"])
    other = m.loc[~m.Country.isin(filled), v]
    print(f"    {v:9s} filled value {val:.4f} | mean of non-filled rows {other.mean():.4f} | countries filled: {len(filled)}")
lib.save(const, "02_constant_series.csv")

# ---------------------------------------------------------------- Egypt replacement
eg = pd.read_csv(os.path.join(lib.INPUTS, "egypt_debt_npl.csv"))
mc = lib.load_macro(corrected=True)
cmp_ = m[m.Country == "Egypt"][["Year", "Debt", "NPL"]].merge(
    mc[mc.Country == "Egypt"][["Year", "Debt", "NPL"]], on="Year", suffixes=("_fill", "_published"))
print("\n  Egypt: column-mean fill -> published values (inputs/egypt_debt_npl.csv)")
print(cmp_.to_string(index=False))
for v in ["Debt", "NPL"]:
    zf = (cmp_[v + "_fill"] - m[v].mean()) / m[v].std(ddof=0)
    zp = (cmp_[v + "_published"] - mc[v].mean()) / mc[v].std(ddof=0)
    print(f"  {v}: standardised value of Egypt, fill {zf.mean():+.2f} -> published {zp.min():+.2f} to {zp.max():+.2f}")
lib.save(cmp_, "02_egypt_replacement.csv")
lib.save(mc, "02_macro_corrected.csv")
remaining = const[const.Country != "Egypt"]
print(f"\n  Remaining column-mean series (not training countries): {len(remaining)}")

train_countries = ["South Africa", "Egypt", "Kenya", "Uganda"]
print("  Training countries with filled series after the replacement:",
      remaining[remaining.Country.isin(train_countries)].values.tolist())

print("\n  Range of governance variables (WGI .EST would be about -2.5..2.5; 0-100 = percentile rank):")
print(m[["GovEff", "PolStab", "RuleLaw"]].describe().loc[["min", "max"]].round(2).to_string())
vix_spread = m.groupby("Year")["VIX"].agg(lambda x: x.max() - x.min()).max()
print(f"\n  VIX identical across countries within each year: {vix_spread == 0}")
