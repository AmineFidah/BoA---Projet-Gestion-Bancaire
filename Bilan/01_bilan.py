# Step 8 of the pipeline: impact of the expansion on Bank of Africa's balance sheet
#
# Simplified consolidated balance sheet (pipeline section 8), before and after the expansion:
#   assets:      loans C + dC, other assets          total A + dC
#   liabilities: deposits D + dD, interbank F + (dC - dD), equity CP
#   dC = sum of the new exposures EAD_i of the countries retained
# Central case:   RN' = RN + sum_i (Pi_i - EL_i)
# Scenario s:     RN^(s) = RN + sum_i (Pi_i - L_i(m_s))
# Ratios:         LDR = (C + dC) / (D + dD)        ROE = RN / CP          ROA = RN / (A + dC)
#                 TCS = (CS + new defaults) / (C + dC), new defaults = sum PD_i EAD_i (central)
#                                                                       or sum DR_i(m_s) EAD_i (scenario)
# Solvency:       net loss^(s) = L(m_s) - sum Pi_i ; equity left = (CP - net loss^+) / CP
#
# Strategies compared (cumulative expansion waves of step 7):
#   wave 1 | waves 1-2 | waves 1-3 | waves 1-4 (all 22 countries)
#
# Inputs (paths relative to the repo root):
#   Raroc/raroc_2025.csv           Pi_i, EL_i, EC_i, wave, PD (step 7)
#   Copule/copule_resultats.xlsx   sheet Scenarios: DR_i(m_s), L_i(m_s) (step 5)
#   Raroc/data/boa_group.csv       BoA consolidated figures 2025 (annual report, press presentation)
# Outputs:
#   Bilan/bilan_resultats.xlsx     Notes, Summary, one sheet of ratios per strategy, Strategies
#   Bilan/bilan_ratios.csv         every ratio, every strategy and scenario
#   Bilan/bilan_roe.png            ROE and equity left by strategy and scenario
#   Bilan/bilan_tables.tex         tables used by Docs/bilan_etape8.tex
#
# Run from the repo root:  python Bilan/01_bilan.py

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Bilan"
YEAR = 2025
LOCAL_DEPOSIT_SHARE = 0.0   # dD / dC: new loans funded by the subsidiaries' local deposits (0 = all interbank)
SCENARIOS = ["Central", "Ralentissement", "Crise severe", "Crise + rho 0.24", "PD prudentes"]
STRATEGIES = {"Vague 1": [1], "Vagues 1-2": [1, 2], "Vagues 1-3": [1, 2, 3], "Vagues 1-4": [1, 2, 3, 4]}
SCEN_FR = {"Central": "Central", "Ralentissement": "Ralentissement", "Crise severe": "Crise sévère",
           "Crise + rho 0.24": "Crise + $\\rho$ fort", "PD prudentes": "PD prudentes"}


def load():
    r = pd.read_csv(ROOT / "Raroc" / "raroc_2025.csv", index_col=0)
    sc = pd.read_excel(ROOT / "Copule" / "copule_resultats.xlsx", sheet_name="Scenarios")
    boa = pd.read_csv(ROOT / "Raroc" / "data" / "boa_group.csv")
    boa = boa[boa.year == YEAR].set_index("item").value_mad_m
    return r, sc, boa


def balance_before(boa):
    C, D, A = boa["gross_loans"], boa["customer_deposits"], boa["total_assets"]
    CP, RN = boa["equity_group_share"], boa["net_income_group_share"]
    CS = boa["npl_ratio_pct"] / 100 * C                  # stock of non-performing loans
    return dict(C=C, D=D, A=A, CP=CP, RN=RN, CS=CS)


def ratios(b, dC, dD, dRN, new_defaults, net_loss):
    """Ratios of the course (section 6 'L'analyse bancaire') after an expansion dC."""
    RN = b["RN"] + dRN
    return {"LDR": (b["C"] + dC) / (b["D"] + dD),
            "ROE": RN / b["CP"],
            "ROA": RN / (b["A"] + dC),
            "TCS": (b["CS"] + new_defaults) / (b["C"] + dC),
            "Equity left": (b["CP"] - max(net_loss, 0.0)) / b["CP"],
            "Net income": RN}


def compute():
    r, sc, boa = load()
    b = balance_before(boa)
    dr = sc.pivot(index="Country", columns="Scenario", values="DR_i(m_s)")
    loss = sc.pivot(index="Country", columns="Scenario", values="L_i(m_s)")
    before = ratios(b, 0.0, 0.0, 0.0, 0.0, 0.0)
    rows, strat = [], []
    for name, waves in STRATEGIES.items():
        sel = r[r["Wave"].isin(waves)]
        ead = sel["EAD (MAD m)"]
        dC = ead.sum()
        dD = LOCAL_DEPOSIT_SHARE * dC
        pi = sel["Pi"].sum()
        strat.append({"Strategy": name, "Countries": len(sel), "dC": dC, "dD": dD, "dF": dC - dD,
                      "dC / C": dC / b["C"], "Pi": pi, "EL": sel["EL"].sum(), "EC": sel["EC"].sum(),
                      "Pi - EL": pi - sel["EL"].sum()})
        rows.append({"Strategy": name, "Scenario": "Avant", **before})
        for s in SCENARIOS:
            if s == "Central":
                L, nd = sel["EL"].sum(), (sel["PD"] * ead).sum()
            else:
                L, nd = loss.loc[sel.index, s].sum(), (dr.loc[sel.index, s] * ead).sum()
            rows.append({"Strategy": name, "Scenario": s,
                         **ratios(b, dC, dD, pi - L, nd, L - pi), "Loss": L, "Pi": pi})
    return pd.DataFrame(rows), pd.DataFrame(strat), b, boa


# Outputs ---------------------------------------------------------------------------------------------
def fr(x, dec=0):
    return f"{x:,.{dec}f}".replace(",", "\\,").replace(".", "{,}").replace("-", "$-$")


def pct(x, dec=1):
    return fr(100 * x, dec) + "\\,\\%"


def latex_tables(res, strat, b, boa):
    L = []
    # balance sheet before, from the published figures
    L.append("\\newcommand{\\TableauBilanAvant}{")
    for lab, k in [("Crédits bruts $C$", "C"), ("Dépôts de la clientèle $D$", "D"), ("Total du bilan $A$", "A"),
                   ("Capitaux propres part du groupe CP", "CP"), ("Résultat net part du groupe RN", "RN"),
                   ("Créances en souffrance CS ($10{,}8\\,\\% \\times C$)", "CS")]:
        L.append(f"{lab} & {fr(b[k])} \\\\")
    L.append("}")
    # strategies
    L.append("\\newcommand{\\TableauStrategies}{")
    for _, s in strat.iterrows():
        L.append(f"{s['Strategy']} & {int(s['Countries'])} & {fr(s['dC'])} & {pct(s['dC / C'])} & {fr(s['Pi'])} & "
                 f"{fr(s['EL'])} & {fr(s['Pi - EL'])} \\\\")
    L.append("}")
    # one ratio table per strategy
    for i, name in enumerate(STRATEGIES):
        d = res[res.Strategy == name].set_index("Scenario")
        cols = ["Avant"] + SCENARIOS
        L.append(f"\\newcommand{{\\TableauRatios{'ABCD'[i]}}}{{")
        for lab, k, dec in [("LDR", "LDR", 1), ("ROE", "ROE", 1), ("ROA", "ROA", 2), ("TCS", "TCS", 1),
                            ("Fonds propres restants", "Equity left", 1)]:
            L.append(f"{lab} & " + " & ".join(pct(d.loc[c, k], dec) for c in cols) + " \\\\")
        L.append(f"Résultat net (MDH) & " + " & ".join(fr(d.loc[c, "Net income"]) for c in cols) + " \\\\")
        L.append("}")
    # summary across strategies
    L.append("\\newcommand{\\TableauSynthese}{")
    for name in STRATEGIES:
        d = res[res.Strategy == name].set_index("Scenario")
        L.append(f"{name} & {pct(d.loc['Central', 'ROE'])} & {pct(d.loc['Crise severe', 'ROE'])} & "
                 f"{pct(d.loc['Crise + rho 0.24', 'ROE'])} & {pct(d.loc['Central', 'LDR'])} & "
                 f"{pct(d.loc['Crise severe', 'TCS'])} & {pct(d.loc['Crise + rho 0.24', 'Equity left'])} \\\\")
    L.append("}")
    L.append("\\newcommand{\\ScenarioHeads}{" + " & ".join(["Avant"] + [SCEN_FR[s] for s in SCENARIOS]) + "}")
    before = res[(res.Scenario == "Avant")].iloc[0]
    for k, v in {"ROEavant": pct(before["ROE"]), "ROAavant": pct(before["ROA"], 2),
                 "LDRavant": pct(before["LDR"]), "TCSavant": pct(before["TCS"])}.items():
        L.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    (OUT / "bilan_tables.tex").write_text("\n".join(L) + "\n", encoding="utf-8")


def plot(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.8))
    x = np.arange(len(SCENARIOS))
    w = 0.2
    colors = ["#1f6f43", "#7fb069", "#e3a33b", "#b5413a"]
    before = res[res.Scenario == "Avant"].iloc[0]
    for i, name in enumerate(STRATEGIES):
        d = res[(res.Strategy == name) & (res.Scenario != "Avant")].set_index("Scenario").loc[SCENARIOS]
        a1.bar(x + (i - 1.5) * w, 100 * d["ROE"], w, color=colors[i], label=name)
        a2.bar(x + (i - 1.5) * w, 100 * d["Equity left"], w, color=colors[i], label=name)
    labels = ["Central", "Ralentiss.", "Crise sévère", "Crise + ρ fort", "PD prudentes"]
    a1.axhline(100 * before["ROE"], color="#1f3a93", ls="--", lw=1)
    a1.text(-0.45, 100 * before["ROE"] + 0.3, f"ROE avant {100 * before['ROE']:.1f} %", color="#1f3a93", fontsize=8)
    a1.set(xticks=x, xticklabels=labels, ylabel="ROE (%)", title="ROE du groupe après expansion")
    a2.set(xticks=x, xticklabels=labels, ylabel="Fonds propres restants (%)", ylim=(80, 101),
           title="Fonds propres restants après la perte nette")
    handles, labs = a1.get_legend_handles_labels()
    fig.legend(handles, labs, loc="lower center", ncol=4, fontsize=9, frameon=False)
    for a in (a1, a2):
        a.tick_params(axis="x", labelsize=8.5)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(OUT / "bilan_roe.png", dpi=150)


def main():
    res, strat, b, boa = compute()
    notes = pd.DataFrame({"Notes": [
        f"Balance sheet before: BoA consolidated figures {YEAR} (Rapport de Gestion {YEAR}; press presentation for the "
        "non-performing loan ratio 10.8 %). RN and CP are group-share figures, so ROE before = 12.0 %.",
        "dC = 1 000 MAD m per country retained (placeholder EAD of steps 5-7); results scale with this amount.",
        f"dD = {LOCAL_DEPOSIT_SHARE:.0%} of dC: the new loans are funded by interbank or head-office money (conservative for LDR).",
        "Pi is the return before credit losses and before tax; the pipeline adds it to net income as is.",
        "Central: expected losses EL and new defaults PD x EAD. Scenarios: losses L(m_s) and defaults DR(m_s) x EAD from the copula.",
        "Strategies are the cumulative expansion waves of step 7.",
    ]})
    with pd.ExcelWriter(OUT / "bilan_resultats.xlsx") as xw:
        notes.to_excel(xw, sheet_name="Notes", index=False)
        strat.to_excel(xw, sheet_name="Strategies", index=False)
        for name in STRATEGIES:
            d = res[res.Strategy == name].set_index("Scenario")[["LDR", "ROE", "ROA", "TCS", "Equity left", "Net income"]]
            d.T.to_excel(xw, sheet_name=name)
    res.to_csv(OUT / "bilan_ratios.csv", index=False)
    latex_tables(res, strat, b, boa)
    plot(res)

    pd.set_option("display.width", 220)
    print("Balance sheet before (MAD m):", {k: round(v) for k, v in b.items()})
    print(strat.round(3).to_string(index=False))
    for name in STRATEGIES:
        d = res[res.Strategy == name].set_index("Scenario")[["LDR", "ROE", "ROA", "TCS", "Equity left", "Net income"]]
        print(f"\n== {name}"); print(d.T.round(4).to_string())


if __name__ == "__main__":
    main()
