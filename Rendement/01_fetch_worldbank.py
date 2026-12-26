# Step 6 of the pipeline, data: bank net interest margin and cost-to-income ratio by country
#
#   m_i  = bank net interest margin (%)   World Bank GFDD, indicator GFDD.EI.01
#   CE_i = bank cost-to-income ratio (%)  World Bank GFDD, indicator GFDD.EI.07
#   used later in  Pi_i = EAD_i * m_i * (1 - CE_i)  (pipeline section 6)
#
# Source: World Bank API v2, source 32 (Global Financial Development), computed from
# bank-by-bank Bankscope / Orbis data. No API key needed.
# Outputs:
#   Rendement/data/gfdd_raw.csv        one row per country-year-indicator, as returned by the API
#   Rendement/data/gfdd_panel.csv      one row per country-year, both indicators side by side
#   Rendement/data/gfdd_coverage.csv   years available, last year and last value by country
#   Rendement/data/imf_fsibsis_annual_raw.csv, imf_fsibsis_quarterly_raw.csv
#                                      IMF bank income statements, used by 02_complete_2025.py
#
# Run from the repo root:  python Rendement/01_fetch_worldbank.py

import json
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Rendement" / "data"
OUT.mkdir(parents=True, exist_ok=True)

INDICATORS = {"GFDD.EI.01": "nim", "GFDD.EI.07": "cost_income"}
YEARS = "2010:2025"

# 22 countries of selection_pays_BoA.pdf; names as in Regression/results/05_predictions_2025.csv
COUNTRIES = {
    "CIV": "Côte d'Ivoire", "SEN": "Senegal", "BEN": "Benin", "BFA": "Burkina Faso", "MLI": "Mali",
    "CMR": "Cameroon", "GAB": "Gabon", "COG": "Congo, Rep.", "DJI": "Djibouti", "KEN": "Kenya",
    "ETH": "Ethiopia", "RWA": "Rwanda", "UGA": "Uganda", "TZA": "Tanzania", "MDG": "Madagascar",
    "COD": "Congo, Dem. Rep.", "GHA": "Ghana", "NGA": "Nigeria", "ZMB": "Zambia", "AGO": "Angola",
    "ZAF": "South Africa", "TUN": "Tunisia",
}
# the API sometimes leaves countryiso3code empty; country.id (ISO2) is always filled
ISO2_TO_ISO3 = {
    "CI": "CIV", "SN": "SEN", "BJ": "BEN", "BF": "BFA", "ML": "MLI", "CM": "CMR", "GA": "GAB", "CG": "COG",
    "DJ": "DJI", "KE": "KEN", "ET": "ETH", "RW": "RWA", "UG": "UGA", "TZ": "TZA", "MG": "MDG", "CD": "COD",
    "GH": "GHA", "NG": "NGA", "ZM": "ZMB", "AO": "AGO", "ZA": "ZAF", "TN": "TUN",
}


def fetch(indicator):
    url = (f"https://api.worldbank.org/v2/country/{';'.join(COUNTRIES)}/indicator/{indicator}"
           f"?source=32&format=json&date={YEARS}&per_page=5000")
    with urllib.request.urlopen(url, timeout=60) as r:
        meta, rows = json.load(r)
    assert meta["pages"] == 1, "more than one page: raise per_page"
    out = []
    for x in rows:
        iso3 = ISO2_TO_ISO3[x["country"]["id"]]
        out.append({"iso3": iso3, "Country": COUNTRIES[iso3], "Year": int(x["date"]),
                    "indicator": indicator, "variable": INDICATORS[indicator], "value": x["value"]})
    return meta["lastupdated"], out


def fetch_imf():
    """IMF Financial Soundness Indicators, income statement and balance sheet of deposit takers
    (dataflow FSIBSIS, api.imf.org SDMX 2.1), annual and quarterly (year-to-date), local currency."""
    items = "NINTINC_XDC+TA_XDC+ATA_XDC+GINC_XDC+NNINTEXP_XDC+INTINC_XDC+INTEXP_XDC"
    for freq, name in [("A", "imf_fsibsis_annual_raw.csv"), ("Q", "imf_fsibsis_quarterly_raw.csv")]:
        url = (f"https://api.imf.org/external/sdmx/2.1/data/IMF.STA,FSIBSIS/"
               f"{'+'.join(COUNTRIES)}..{items}.{freq}?startPeriod=2010")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                   "Accept": "application/vnd.sdmx.data+csv;version=1.0.0"})
        with urllib.request.urlopen(req, timeout=300) as r:
            (OUT / name).write_bytes(r.read())


def main():
    fetch_imf()
    raw, updated = [], {}
    for ind in INDICATORS:
        updated[ind], rows = fetch(ind)
        raw += rows
    raw = pd.DataFrame(raw).sort_values(["Country", "variable", "Year"])
    raw.to_csv(OUT / "gfdd_raw.csv", index=False)

    panel = (raw.pivot_table(index=["iso3", "Country", "Year"], columns="variable", values="value")
             .reset_index().sort_values(["Country", "Year"]))
    panel.columns.name = None
    panel.to_csv(OUT / "gfdd_panel.csv", index=False)

    cov = []
    for (iso, c), g in raw.groupby(["iso3", "Country"]):
        row = {"iso3": iso, "Country": c}
        for v in INDICATORS.values():
            s = g[(g.variable == v) & g.value.notna()].set_index("Year")["value"]
            row[f"{v}_n_years"] = len(s)
            row[f"{v}_first"] = s.index.min() if len(s) else None
            row[f"{v}_last"] = s.index.max() if len(s) else None
            row[f"{v}_last_value"] = s.iloc[-1] if len(s) else None
        cov.append(row)
    cov = pd.DataFrame(cov).sort_values("Country")
    cov.to_csv(OUT / "gfdd_coverage.csv", index=False)

    pd.set_option("display.width", 200)
    print("API last updated:", updated)
    print(cov.to_string(index=False))


if __name__ == "__main__":
    main()
