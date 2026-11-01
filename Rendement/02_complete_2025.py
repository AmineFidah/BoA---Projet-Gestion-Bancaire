# Step 6 of the pipeline, data: complete m_i (net interest margin) and CE_i (cost-to-income) up to 2025
#
# Base series: World Bank GFDD (GFDD.EI.01, GFDD.EI.07), 2010 to 2019-2021 depending on the country.
# Recent information: IMF Financial Soundness Indicators, income statement of deposit takers (FSIBSIS),
#   m  = net interest income / average total assets        (NINTINC / ATA)
#   CE = noninterest expenses / gross income                (NNINTEXP / GINC)
# available up to 2024-2025 for 16 of the 22 countries (not Benin, Burkina Faso, Cote d'Ivoire, Mali,
# Senegal, Tunisia). Quarterly IMF flows are year-to-date, so Q4 = full year: Q4 fills a missing annual value.
#
# Method, chosen by the backtest in section 4 (last 4 known GFDD years hidden, then predicted):
#   countries with IMF data:    x_t = 1/2 (FSI_t + gap) + 1/2 mean of the last 3 GFDD years
#                               gap = mean (GFDD - FSI) over the last 3 GFDD years (splice on the GFDD level)
#                               the last IMF year is carried one year forward (2024 -> 2025) if needed
#   IMF moving against GFDD (negative correlation on >= 5 common years: Cameroon, Ethiopia margin):
#                               treated as without IMF data
#   countries without IMF data: x_t = mean of the last 3 GFDD years
#   gaps inside a GFDD series:  linear interpolation; years before the first value: first value
#   Congo, Rep. (no GFDD margin, one GFDD cost-income year): mean of Cameroon and Gabon
# Before that, the IMF ratios are cleaned: isolated spikes removed, reviewed level breaks neutralised.
# Backtest RMSE, countries with IMF data: margin 1.35 pt (last-3 mean 1.38, last value 2.00,
# linear trend 2.56); cost-income 6.5 pts (last-3 mean 7.4, last value 6.8, linear trend 10.3).
#
# Inputs (01_fetch_worldbank.py, and the IMF FSIBSIS files downloaded from api.imf.org, SDMX 2.1):
#   Rendement/data/gfdd_panel.csv, imf_fsibsis_annual_raw.csv, imf_fsibsis_quarterly_raw.csv
# Outputs:
#   Rendement/data/m_ce_2010_2025.csv     22 countries x 2010-2025, value and source of every cell
#   Rendement/data/m_ce_2025.csv          the 2025 values used by step 6
#   Rendement/data/fsi_ratios_clean.csv   IMF ratios before and after cleaning
#   Rendement/data/backtest_methods.csv   backtest errors by method
#
# Run from the repo root:  python Rendement/02_complete_2025.py

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "Rendement" / "data"
YEARS = range(2010, 2026)
VARS = ["nim", "cost_income"]
CEMAC_PEERS = ["CMR", "GAB"]   # Congo, Rep. has almost no GFDD data: mean of its CEMAC peers
MIN_OVERLAP, MIN_CORR = 5, 0.0  # IMF dropped if it moves against GFDD (negative correlation on >= 5 common years)

# 1. Data cleaning decisions -----------------------------------------------------
# GFDD point outliers (more than 3.5 robust SD from the country median)
GFDD_OUTLIERS = [("NGA", "cost_income", 2010),   # 202 %, then 67 % in 2011
                 ("ETH", "nim", 2012)]           # 2.2 %, between 5.5 and 6.9 %
# IMF spikes: one year far from its neighbours, back the year after
FSI_SPIKES = [("AGO", "cost_income", 2018),      # 30.8 %, neighbours about 49 %
              ("AGO", "cost_income", 2020)]      # 118.2 %, neighbours about 45 %
# IMF level breaks, reviewed one by one: the jump is removed from the break year onwards, so only the
# movements within each regime are used. Shifts confirmed by GFDD or by economics are kept
# (Nigeria cost-income 2023: FX revaluation gains after the naira devaluation; Zambia cost-income 2021:
# also in GFDD).
FSI_BREAKS = [("TZA", "nim", 2016),              # 6.9 -> 10.8 %, GFDD flat (8.8 -> 9.1 %)
              ("TZA", "nim", 2022),              # 10.2 -> 6.8 %, reverses the 2016 break
              ("CMR", "nim", 2024), ("GAB", "nim", 2024), ("COG", "nim", 2024),
              ("CMR", "cost_income", 2024), ("GAB", "cost_income", 2024), ("COG", "cost_income", 2024)]
# CEMAC 2024: margin -40 % and cost-income +35 points in the three countries the same year,
# a reporting change rather than an economic shock.


# 2. Loading ---------------------------------------------------------------------
def load_gfdd():
    g = pd.read_csv(DATA / "gfdd_panel.csv")
    for iso, v, y in GFDD_OUTLIERS:
        g.loc[(g.iso3 == iso) & (g.Year == y), v] = np.nan
    return g


def load_fsi():
    cols = ["COUNTRY", "SECTOR", "INDICATOR", "TIME_PERIOD", "OBS_VALUE"]
    a = pd.read_csv(DATA / "imf_fsibsis_annual_raw.csv", usecols=cols)
    q = pd.read_csv(DATA / "imf_fsibsis_quarterly_raw.csv", usecols=cols)
    a, q = a[a.SECTOR == "S12CFSI"].copy(), q[q.SECTOR == "S12CFSI"].copy()
    a["Year"] = a.TIME_PERIOD.astype(int)
    q = q[q.TIME_PERIOD.str.endswith("Q4")].copy()           # year-to-date: Q4 = full year
    q["Year"] = q.TIME_PERIOD.str[:4].astype(int)
    both = pd.concat([a.assign(src="annual"), q.assign(src="Q4")])
    both = both.sort_values("src").drop_duplicates(["COUNTRY", "INDICATOR", "Year"])   # annual first
    w = both.pivot_table(index=["COUNTRY", "Year"], columns="INDICATOR", values="OBS_VALUE")
    f = pd.DataFrame({"nim": 100 * w.NINTINC_XDC / w.ATA_XDC,
                      "cost_income": 100 * w.NNINTEXP_XDC / w.GINC_XDC}).reset_index()
    f = f.rename(columns={"COUNTRY": "iso3"})
    f = f[f.Year.isin(YEARS)]
    raw = f.copy()
    for iso, v, y in FSI_SPIKES:
        f.loc[(f.iso3 == iso) & (f.Year == y), v] = np.nan
    for iso, v, y in FSI_BREAKS:
        s = f[f.iso3 == iso].set_index("Year")[v].dropna()
        prev = s.loc[:y - 1]
        if y in s.index and len(prev):
            jump = s[y] - prev.iloc[-1]
            f.loc[(f.iso3 == iso) & (f.Year >= y), v] -= jump
    out = raw.merge(f, on=["iso3", "Year"], suffixes=("_raw", "_clean"))
    out.to_csv(DATA / "fsi_ratios_clean.csv", index=False)
    # last IMF year carried one year forward (2024 -> 2025 when the 2025 figures are not out yet)
    full = (f.set_index(["iso3", "Year"]).unstack("iso3").reindex(YEARS)
            .ffill(limit=1).stack("iso3", future_stack=True).reset_index())
    return full[["iso3", "Year"] + VARS]


# 3. Forecasting rules ------------------------------------------------------------
def last3(s):
    return s.dropna().iloc[-3:].mean()


def splice_gap(gfdd, fsi):
    """Mean GFDD - FSI over the last 3 GFDD years that also have an IMF value."""
    common = [y for y in gfdd.dropna().index[-3:] if pd.notna(fsi.get(y))]
    return np.mean([gfdd[y] - fsi[y] for y in common]) if common else np.nan


def imf_tracks(gfdd, fsi):
    """True if the IMF series measures the same thing as GFDD: enough common years, correlated levels."""
    if fsi is None:
        return False
    common = pd.concat([gfdd, fsi], axis=1, keys=["g", "f"]).dropna()
    return len(common) >= MIN_OVERLAP and common.g.corr(common.f) >= MIN_CORR


def predict(gfdd, fsi, years):
    """Forecast for `years` from a GFDD history and (optionally) the IMF series. Returns values, method."""
    base = last3(gfdd)
    gap = splice_gap(gfdd, fsi) if imf_tracks(gfdd, fsi) else np.nan
    out = {}
    for t in years:
        if pd.notna(gap) and pd.notna(fsi.get(t)):
            out[t] = (0.5 * (fsi[t] + gap) + 0.5 * base, "combination IMF + last-3 mean")
        else:
            out[t] = (base, "last-3 mean")
    return out


# 4. Backtest: hide the last 4 GFDD years, predict them ---------------------------
def backtest(g, f, horizon=4):
    rows = []
    for v in VARS:
        G = g.pivot(index="iso3", columns="Year", values=v)
        F = f.pivot(index="iso3", columns="Year", values=v)
        for iso, s in G.iterrows():
            s = s.dropna()
            if len(s) < 8:
                continue
            train, test = s.iloc[:-horizon], s.iloc[-horizon:]
            fs = F.loc[iso] if iso in F.index else None
            cand = {"last value": {t: train.iloc[-1] for t in test.index},
                    "last-3 mean": {t: last3(train) for t in test.index},
                    "last-5 mean": {t: train.iloc[-5:].mean() for t in test.index},
                    "linear trend (5 y)": {t: np.polyval(np.polyfit(train.index[-5:], train.iloc[-5:], 1), t)
                                           for t in test.index}}
            has_imf = (fs is not None and pd.notna(splice_gap(train, fs))
                       and all(pd.notna(fs.get(t)) for t in test.index))
            if has_imf:
                gap = splice_gap(train, fs)
                cand["IMF spliced (all)"] = {t: fs[t] + gap for t in test.index}
                cand["combination (all)"] = {t: 0.5 * (fs[t] + gap) + 0.5 * last3(train) for t in test.index}
                # final rule: IMF only if it tracks GFDD on the training years, else last-3 mean
                cand["FINAL RULE"] = {t: v_ for t, (v_, _) in predict(train, fs, test.index).items()}
            for m, p in cand.items():
                for t in test.index:
                    rows.append(dict(variable=v, iso3=iso, method=m, horizon=t - train.index[-1],
                                     error=p[t] - test[t], has_imf=has_imf,
                                     imf_tracks=has_imf and imf_tracks(train, fs)))
    bt = pd.DataFrame(rows)
    bt.to_csv(DATA / "backtest_methods.csv", index=False)
    summ = (bt.groupby(["variable", "has_imf", "imf_tracks", "method"]).error
            .agg(RMSE=lambda e: np.sqrt(np.mean(e ** 2)), MAE=lambda e: e.abs().mean(), n="count")
            .reset_index().sort_values(["variable", "has_imf", "imf_tracks", "RMSE"]))
    return summ


# 5. Completion 2010-2025 ---------------------------------------------------------
def complete(g, f):
    names = g.drop_duplicates("iso3").set_index("iso3").Country
    rows = []
    for v in VARS:
        G = g.pivot(index="iso3", columns="Year", values=v).reindex(columns=YEARS)
        F = f.pivot(index="iso3", columns="Year", values=v).reindex(columns=YEARS)
        for iso in names.index:
            s, fs = G.loc[iso], (F.loc[iso] if iso in F.index else None)
            obs = s.dropna()
            if len(obs) >= 3:
                last = obs.index[-1]
                inner = s.loc[:last].interpolate(limit_area="inside")
                fut = predict(s.loc[:last], fs, [t for t in YEARS if t > last])
                for t in YEARS:
                    if t <= last:
                        if pd.notna(s[t]):
                            val, src = s[t], "World Bank GFDD"
                        elif pd.notna(inner[t]):
                            val, src = inner[t], "interpolated"
                        else:
                            val, src = obs.iloc[0], "first value carried back"
                    else:
                        val, src = fut[t]
                    rows.append(dict(iso3=iso, Country=names[iso], Year=t, variable=v, value=val, source=src))
    long = pd.DataFrame(rows)
    # Congo, Rep.: not enough GFDD data (no margin, one cost-income year): mean of its CEMAC peers
    peers = long[long.iso3.isin(CEMAC_PEERS)].groupby(["Year", "variable"]).value.mean().reset_index()
    long = pd.concat([long, peers.assign(iso3="COG", Country=names["COG"], source="CEMAC peers mean")])
    wide = long.pivot_table(index=["iso3", "Country", "Year"], columns="variable",
                            values=["value", "source"], aggfunc="first")
    wide.columns = [f"{v}" if a == "value" else f"{v}_source" for a, v in wide.columns]
    wide = wide.reset_index()[["iso3", "Country", "Year", "nim", "nim_source", "cost_income", "cost_income_source"]]
    return wide


def main():
    g, f = load_gfdd(), load_fsi()
    summ = backtest(g, f)
    panel = complete(g, f)
    panel.to_csv(DATA / "m_ce_2010_2025.csv", index=False)
    y25 = panel[panel.Year == 2025].drop(columns="Year")
    y25.to_csv(DATA / "m_ce_2025.csv", index=False)

    pd.set_option("display.width", 220)
    print("Backtest (last 4 GFDD years hidden), errors in percentage points:")
    print(summ.round(3).to_string(index=False))
    print("\nSources of the 2025 values:")
    print(pd.concat([y25.nim_source.value_counts(), y25.cost_income_source.value_counts()], axis=1,
                    keys=["nim", "cost_income"]).fillna(0).astype(int).to_string())
    print("\n2025 values (%):")
    print(y25.round(2).to_string(index=False))
    assert panel[["nim", "cost_income"]].notna().all().all()
    assert len(panel) == 22 * len(YEARS)


if __name__ == "__main__":
    main()
