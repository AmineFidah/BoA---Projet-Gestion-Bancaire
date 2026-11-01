# Steps 6 and 7 of the pipeline: return Pi_i, RAROC by scenario, ranking and decision
#
#   Pi_i            = EAD_i * m_i * (1 - CE_i)                 (step 6; no FX channel, so d_i = 0)
#   RAROC_i         = (Pi_i - EL_i) / EC_i                      (expected, central scenario)
#   RAROC_i^(s)     = (Pi_i - L_i(m_s)) / EC_i                  (realised if year s happens)
#   threshold       = ROE of Bank of Africa = net income group share / equity group share
#
# Decision rule (pipeline section 7.3):
#   Develop / Enter  RAROC_i > ROE_BoA and RAROC_i^(severe crisis) >= -100 %
#   Maintain         RAROC_i > ROE_BoA but the severe-crisis loss is not covered (RAROC^(crise) < -100 %),
#                    or RAROC_i within NEAR_THRESHOLD of ROE_BoA
#   Reduce / Do not enter   RAROC_i < ROE_BoA
# Robustness check (pipeline section 9): the top 3 by central RAROC should stay the top 3 in the
# "Crise + rho 0.24" and "PD prudentes" scenarios.
#
# Inputs (paths relative to the repo root):
#   Rendement/data/m_ce_2025.csv       m_i and CE_i 2025 (step 6 data)
#   Copule/copule_resultats.xlsx       EAD, PD, EL_i, EC_i (sheet Capital), L_i(m_s) (sheet Scenarios)
#   Raroc/data/boa_group.csv           BoA consolidated figures (annual reports 2024 and 2025)
# Outputs:
#   Raroc/raroc_resultats.xlsx         Inputs, Return, RAROC by scenario, Decision, Robustness, Notes
#   Raroc/raroc_2025.csv               one row per country: Pi, EL, EC, RAROC by scenario, decision
#
# Run from the repo root:  python Raroc/01_raroc.py

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Raroc"
YEAR = 2025
NEAR_THRESHOLD = 0.02      # +/- 2 points around ROE_BoA: "close to the threshold"
SEVERE = "Crise severe"
ROBUSTNESS = ["Crise + rho 0.24", "PD prudentes"]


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


def main():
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

    # step 7: RAROC, central (expected losses) and one column per scenario (realised losses)
    losses = sc.pivot(index="Country", columns="Scenario", values="L_i(m_s)")
    scen = list(dict.fromkeys(sc.Scenario))                       # keep the pipeline order
    raroc = pd.DataFrame(index=df.index)
    raroc["Central"] = (df["Pi"] - df["EL"]) / df["EC"]
    for s in scen[1:]:
        raroc[s] = (df["Pi"] - losses[s]) / df["EC"]

    c, crisis = raroc["Central"], raroc[SEVERE]
    near = (c - roe).abs() <= NEAR_THRESHOLD
    entry = df["BoA"] == "entry"
    decision = np.select(
        [(c > roe) & (crisis >= -1) & ~near, (c > roe - NEAR_THRESHOLD) & ((crisis < -1) | near)],
        ["develop", "maintain"], default="reduce")
    label = {("develop", False): "Développer", ("develop", True): "Entrer",
             ("maintain", False): "Maintenir sans croissance", ("maintain", True): "Entrer avec prudence",
             ("reduce", False): "Réduire", ("reduce", True): "Ne pas entrer"}
    df["Decision"] = [label[(d, e)] for d, e in zip(decision, entry)]
    df["Crisis loss covered"] = crisis >= -1
    df = df.join(raroc.add_prefix("RAROC "))
    df = df.sort_values("RAROC Central", ascending=False)
    df.insert(0, "Rank", range(1, len(df) + 1))

    # robustness: is the top 3 the same in the stressed scenarios?
    top3 = list(df.index[:3])
    rob = []
    for s in ["Central"] + ROBUSTNESS:
        t = list(raroc[s].sort_values(ascending=False).index[:3])
        rob.append({"Scenario": s, "Top 3": ", ".join(t), "Same as central": set(t) == set(top3)})
    rob = pd.DataFrame(rob)

    notes = pd.DataFrame({"Notes": [
        f"ROE_BoA {YEAR} = net income group share {boa['net_income_group_share']:.0f} / equity group share "
        f"{boa['equity_group_share']:.0f} MAD m = {roe:.2%} (Bank of Africa, Rapport de Gestion {YEAR}).",
        "Pi_i = EAD * m * (1 - CE): m and CE are 2025 values of the local banking sector "
        "(World Bank GFDD extended with IMF FSI, Rendement/02_complete_2025.py), not BoA's own figures.",
        "No FX channel: Pi_i is the same in every scenario (d_i = 0).",
        "EL_i, EC_i and L_i(m_s) come from the copula (Copule/copule_resultats.xlsx); EC_i is computed once, rho = 0.12.",
        "EAD = 1 000 MAD m per country (placeholder): RAROC does not depend on it.",
        f"Decision: develop/enter if RAROC > ROE_BoA and RAROC(severe crisis) >= -100 %; maintain if the crisis "
        f"loss is not covered or RAROC within +/- {NEAR_THRESHOLD:.0%} of ROE_BoA; reduce/do not enter otherwise.",
    ]})

    with pd.ExcelWriter(OUT / "raroc_resultats.xlsx") as xw:
        notes.to_excel(xw, sheet_name="Notes", index=False)
        df.to_excel(xw, sheet_name="RAROC and decision")
        raroc.loc[df.index].to_excel(xw, sheet_name="RAROC by scenario")
        rob.to_excel(xw, sheet_name="Robustness", index=False)
        pd.Series({"ROE_BoA": roe, **boa.to_dict()}, name="value").to_excel(xw, sheet_name="BoA")
    df.to_csv(OUT / "raroc_2025.csv")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    show = df[["Rank", "BoA", "m", "CE", "Pi", "EL", "EC", "RAROC Central", f"RAROC {SEVERE}",
               "RAROC Crise + rho 0.24", "RAROC PD prudentes", "Decision"]]
    print(f"ROE_BoA {YEAR} = {roe:.2%}\n")
    print(show.round(3).to_string())
    print("\nDecisions:", df.Decision.value_counts().to_dict())
    print("\nRobustness of the top 3:")
    print(rob.to_string(index=False))


if __name__ == "__main__":
    main()
