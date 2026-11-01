# Steps 6 and 7 of the pipeline: return Pi_i, RAROC by scenario and expansion strategy
#
#   Pi_i            = EAD_i * m_i * (1 - CE_i)                 (step 6; no FX channel, so d_i = 0)
#   RAROC_i         = (Pi_i - EL_i) / EC_i                      (expected, central scenario)
#   RAROC_i^(s)     = (Pi_i - L_i(m_s)) / EC_i                  (realised if year s happens)
#   ROE_BoA         = net income group share / equity group share
#
# Objective: the expansion of Bank of Africa. RAROC does not accept or reject a country, it sets the
# order of the expansion. Each country falls in one wave:
#   Wave 1  RAROC_i > ROE_BoA, severe-crisis loss covered     expansion that raises BoA's ROE
#   Wave 2  0 < RAROC_i <= ROE_BoA, crisis covered            profitable expansion that dilutes the ROE
#   Wave 3  RAROC_i <= 0, crisis covered                      expected loss, bearable in a crisis
#   Wave 4  severe-crisis loss not covered                    expansion last, small volumes
# "Covered": RAROC_i^(severe crisis) >= -100 %, the crisis loss stays within the capital allocated.
# Expansion order: wave, then RAROC_i. Robustness (pipeline section 9): top 3 in the stressed scenarios.
#
# Inputs (paths relative to the repo root):
#   Rendement/data/m_ce_2025.csv       m_i and CE_i 2025 (step 6 data)
#   Rendement/data/backtest_methods.csv  backtest of the m, CE completion (for the PDF)
#   Copule/copule_resultats.xlsx       EAD, PD, EL_i, EC_i (sheet Capital), L_i(m_s) (sheet Scenarios)
#   Raroc/data/boa_group.csv           BoA consolidated figures (annual reports 2024 and 2025)
# Outputs:
#   Raroc/raroc_resultats.xlsx         Notes, Expansion, RAROC by scenario, Robustness, BoA
#   Raroc/raroc_2025.csv               one row per country: Pi, EL, EC, RAROC by scenario, wave, order
#   Raroc/raroc_expansion.png          RAROC by country, coloured by wave
#   Raroc/raroc_tables.tex             tables used by Docs/raroc_etape6_7.tex
#
# Run from the repo root:  python Raroc/01_raroc.py

import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Raroc"
YEAR = 2025
SEVERE = "Crise severe"
ROBUSTNESS = ["Crise + rho 0.24", "PD prudentes"]
WAVES = {1: "Vague 1 : expansion qui enrichit BoA",
         2: "Vague 2 : expansion rentable qui dilue le ROE",
         3: "Vague 3 : perte attendue, crise couverte",
         4: "Vague 4 : crise non couverte"}
WAVE_COLORS = {1: "#1f6f43", 2: "#7fb069", 3: "#e3a33b", 4: "#b5413a"}
FR = {"Côte d'Ivoire": "Côte d'Ivoire", "Senegal": "Sénégal", "Benin": "Bénin", "Burkina Faso": "Burkina Faso",
      "Mali": "Mali", "Cameroon": "Cameroun", "Gabon": "Gabon", "Congo, Rep.": "Congo", "Djibouti": "Djibouti",
      "Kenya": "Kenya", "Ethiopia": "Éthiopie", "Rwanda": "Rwanda", "Uganda": "Ouganda", "Tanzania": "Tanzanie",
      "Madagascar": "Madagascar", "Congo, Dem. Rep.": "RDC", "Ghana": "Ghana", "Nigeria": "Nigeria",
      "Zambia": "Zambie", "Angola": "Angola", "South Africa": "Afrique du Sud", "Tunisia": "Tunisie"}
SOURCE_FR = {"combination IMF + last-3 mean": "FMI + moyenne 3 ans", "last-3 mean": "moyenne 3 ans",
             "CEMAC peers mean": "voisins CEMAC"}


def load():
    mce = pd.read_csv(ROOT / "Rendement" / "data" / "m_ce_2025.csv").set_index("Country")
    cop = ROOT / "Copule" / "copule_resultats.xlsx"
    inp = pd.read_excel(cop, sheet_name="Inputs").set_index("Country")
    cap = pd.read_excel(cop, sheet_name="Capital").set_index("Country")
    sc = pd.read_excel(cop, sheet_name="Scenarios")
    boa = pd.read_csv(OUT / "data" / "boa_group.csv")
    boa = boa[boa.year == YEAR].set_index("item").value_mad_m
    assert set(mce.index) == set(inp.index), "country names differ between steps 5 and 6"
    return mce, inp, cap, sc, boa


def wave(raroc_central, raroc_crisis, roe):
    if raroc_crisis < -1:
        return 4
    if raroc_central > roe:
        return 1
    return 2 if raroc_central > 0 else 3


def compute():
    mce, inp, cap, sc, boa = load()
    roe = boa["net_income_group_share"] / boa["equity_group_share"]

    df = inp[["BoA", "EAD (MAD m)", "PD", "PD high"]].copy()
    df["m"] = mce["nim"] / 100
    df["CE"] = mce["cost_income"] / 100
    df["m source"] = mce["nim_source"]
    df["CE source"] = mce["cost_income_source"]
    # step 6: return before credit losses
    df["Pi"] = df["EAD (MAD m)"] * df["m"] * (1 - df["CE"])
    df["EL"] = cap["EL"]
    df["EC"] = cap["EC_i = C_i - EL_i"]
    df["Pi - EL"] = df["Pi"] - df["EL"]

    # step 7: RAROC, central (expected losses) and one column per scenario (realised losses)
    losses = sc.pivot(index="Country", columns="Scenario", values="L_i(m_s)")
    scen = list(dict.fromkeys(sc.Scenario))                       # keep the pipeline order
    raroc = pd.DataFrame(index=df.index)
    raroc["Central"] = (df["Pi"] - df["EL"]) / df["EC"]
    for s in scen[1:]:
        raroc[s] = (df["Pi"] - losses[s]) / df["EC"]

    df["Wave"] = [wave(c, k, roe) for c, k in zip(raroc["Central"], raroc[SEVERE])]
    df["Wave label"] = df["Wave"].map(WAVES)
    df["Crisis loss covered"] = raroc[SEVERE] >= -1
    df = df.join(raroc.add_prefix("RAROC "))
    df = df.sort_values(["Wave", "RAROC Central"], ascending=[True, False])
    df.insert(0, "Expansion order", range(1, len(df) + 1))
    entry = df["BoA"] == "entry"
    df["Entry order"] = pd.Series(range(1, entry.sum() + 1), index=df.index[entry])

    # robustness: is the top 3 the same in the stressed scenarios?
    top3 = list(raroc["Central"].sort_values(ascending=False).index[:3])
    rob = []
    for s in ["Central"] + ROBUSTNESS:
        t = list(raroc[s].sort_values(ascending=False).index[:3])
        rob.append({"Scenario": s, "Top 3": ", ".join(t), "Same as central": set(t) == set(top3)})
    return df, raroc, pd.DataFrame(rob), boa, roe


# Outputs -------------------------------------------------------------------------------------------
def fr(x, dec=0):
    """French number format for LaTeX: thin space thousands, decimal comma."""
    return f"{x:,.{dec}f}".replace(",", "\\,").replace(".", "{,}").replace("-", "$-$")


def pct(x, dec=0):
    return fr(100 * x, dec) + "\\,\\%"


def latex_tables(df, rob, boa, roe):
    L = []
    # 2025 return inputs, by country (alphabetical, French names)
    L.append("\\newcommand{\\TableauMCE}{")
    plain = lambda c: unicodedata.normalize("NFKD", FR[c]).encode("ascii", "ignore").decode()
    for c in sorted(df.index, key=plain):
        r = df.loc[c]
        L.append(f"{FR[c]} & {fr(100 * r['m'], 1)} & {SOURCE_FR[r['m source']]} & {fr(100 * r['CE'], 1)} & "
                 f"{SOURCE_FR[r['CE source']]} \\\\")
    L.append("}")
    # backtest of the completion methods
    bt = pd.read_csv(ROOT / "Rendement" / "data" / "backtest_methods.csv")
    rm = bt.groupby(["variable", "has_imf", "method"]).error.agg(lambda e: np.sqrt(np.mean(e ** 2)))
    rows = [("Règle retenue (FMI + moyenne 3 ans, ou moyenne 3 ans)", "FINAL RULE", "last-3 mean"),
            ("Moyenne des 3 dernières années", "last-3 mean", "last-3 mean"),
            ("Dernière valeur connue", "last value", "last value"),
            ("Tendance linéaire sur 5 ans", "linear trend (5 y)", "linear trend (5 y)")]
    L.append("\\newcommand{\\TableauBacktest}{")
    for lab, with_imf, without in rows:
        L.append(f"{lab} & {fr(rm[('nim', True, with_imf)], 2)} & {fr(rm[('cost_income', True, with_imf)], 1)} & "
                 f"{fr(rm[('nim', False, without)], 2)} & {fr(rm[('cost_income', False, without)], 1)} \\\\")
    L.append("}")
    # expansion table, in expansion order, with a rule between waves
    L.append("\\newcommand{\\TableauExpansion}{")
    prev = None
    for c, r in df.iterrows():
        if prev is not None and r["Wave"] != prev:
            L.append("\\midrule")
        prev = r["Wave"]
        cand = " (c)" if r["BoA"] == "entry" else ""
        L.append(f"{int(r['Expansion order'])} & {FR[c]}{cand} & {int(r['Wave'])} & {fr(r['Pi'], 1)} & "
                 f"{fr(r['EL'], 1)} & {fr(r['EC'], 1)} & {fr(r['Pi - EL'], 1)} & {pct(r['RAROC Central'])} & "
                 f"{pct(r['RAROC ' + SEVERE])} & {pct(r['RAROC Crise + rho 0.24'])} & "
                 f"{pct(r['RAROC PD prudentes'])} \\\\")
    L.append("}")
    # entry order of the candidates
    e = df[df["BoA"] == "entry"]
    L.append("\\newcommand{\\OrdreEntree}{" + " $\\rightarrow$ ".join(FR[c] for c in e.index) + "}")
    for k in range(1, 5):
        names = ", ".join(FR[c] for c in df.index[df["Wave"] == k])
        L.append(f"\\newcommand{{\\Vague{'ABCD'[k - 1]}}}{{{names}}}")
        L.append(f"\\newcommand{{\\NVague{'ABCD'[k - 1]}}}{{{int((df['Wave'] == k).sum())}}}")
    # robustness
    L.append("\\newcommand{\\TableauRobustesse}{")
    lab = {"Central": "Central", "Crise + rho 0.24": "Crise + $\\rho$ fort", "PD prudentes": "PD prudentes"}
    for _, r in rob.iterrows():
        L.append(f"{lab[r['Scenario']]} & {', '.join(FR[c] for c in r['Top 3'].split(', '))} & "
                 f"{'oui' if r['Same as central'] else 'non'} \\\\")
    L.append("}")
    # single numbers
    nums = {"ROEboa": pct(roe, 1), "RNPG": fr(boa["net_income_group_share"]), "CPpg": fr(boa["equity_group_share"]),
            "ELmed": pct((df["EL"] / df["EAD (MAD m)"]).median(), 1),
            "PiSupEL": str(int((df["Pi"] > df["EL"]).sum()))}
    for k, v in nums.items():
        L.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    (OUT / "raroc_tables.tex").write_text("\n".join(L) + "\n", encoding="utf-8")


def plot(df, roe):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    d = df.iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 7.5))
    ax.barh([FR[c] + (" (c)" if b == "entry" else "") for c, b in zip(d.index, d["BoA"])],
            100 * d["RAROC Central"], color=[WAVE_COLORS[w] for w in d["Wave"]])
    ax.axvline(0, color="#333333", lw=0.8)
    ax.axvline(100 * roe, color="#1f3a93", ls="--", lw=1.2)
    ax.text(100 * roe + 1, len(d) - 0.6, f"ROE BoA {100 * roe:.1f} %", color="#1f3a93", fontsize=9)
    ax.set_xlabel("RAROC central (%)")
    ax.set_title("Ordre d'expansion : RAROC central par pays et vague  ((c) = candidat à l'entrée)")
    ax.legend(handles=[Patch(color=WAVE_COLORS[k], label=WAVES[k]) for k in WAVES], loc="lower right", fontsize=8.5)
    ax.tick_params(axis="y", labelsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "raroc_expansion.png", dpi=150)


def main():
    df, raroc, rob, boa, roe = compute()
    notes = pd.DataFrame({"Notes": [
        "Objective: the expansion of Bank of Africa. RAROC sets the order of the expansion; no country is rejected.",
        f"ROE_BoA {YEAR} = net income group share {boa['net_income_group_share']:.0f} / equity group share "
        f"{boa['equity_group_share']:.0f} MAD m = {roe:.2%} (Bank of Africa, Rapport de Gestion {YEAR}).",
        "Wave 1: RAROC > ROE_BoA, crisis covered. Wave 2: 0 < RAROC <= ROE_BoA, crisis covered. "
        "Wave 3: RAROC <= 0, crisis covered. Wave 4: severe-crisis loss not covered (RAROC^(crise) < -100 %).",
        "Expansion order: wave, then central RAROC. Entry order: same order, candidates only.",
        "Pi_i = EAD * m * (1 - CE): m and CE are 2025 values of the local banking sector "
        "(World Bank GFDD extended with IMF FSI, Rendement/02_complete_2025.py), not BoA's own figures.",
        "No FX channel: Pi_i is the same in every scenario (d_i = 0).",
        "EL_i, EC_i and L_i(m_s) come from the copula (Copule/copule_resultats.xlsx); EC_i is computed once, rho = 0.12.",
        "EAD = 1 000 MAD m per country (placeholder): RAROC does not depend on it.",
        "Model expected loss (median 3.8 % of exposure) is about 2.7 times BoA's actual cost of risk "
        "(1.4 % of gross loans in 2024): RAROC levels are pessimistic, the order is the information.",
    ]})
    with pd.ExcelWriter(OUT / "raroc_resultats.xlsx") as xw:
        notes.to_excel(xw, sheet_name="Notes", index=False)
        df.to_excel(xw, sheet_name="Expansion")
        raroc.loc[df.index].to_excel(xw, sheet_name="RAROC by scenario")
        rob.to_excel(xw, sheet_name="Robustness", index=False)
        pd.Series({"ROE_BoA": roe, **boa.to_dict()}, name="value").to_excel(xw, sheet_name="BoA")
    df.to_csv(OUT / "raroc_2025.csv")
    latex_tables(df, rob, boa, roe)
    plot(df, roe)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(f"ROE_BoA {YEAR} = {roe:.2%}\n")
    print(df[["Expansion order", "BoA", "Wave", "Pi", "EL", "EC", "Pi - EL", "RAROC Central",
              f"RAROC {SEVERE}", "Entry order"]].round(3).to_string())
    print("\nWaves:", df.Wave.value_counts().sort_index().to_dict())
    print(rob.to_string(index=False))


if __name__ == "__main__":
    main()
