"""Step 7: final model workbook, same layout and style as data/reference_R/model_summary.xlsx.

Writes Regression/model_summary_final.xlsx (top of the folder). Live formulas:
- coefficients, OLS standard errors, R2, sigma, F come from LINEST on the 'Training fit' sheet;
- fitted values, residuals, predictions, PD, upper bounds, LOCO RMSEs and ratios are formulas.
Blue cells are values computed in Python (LOCO refits, leverage, VIF, PCA, robustness variants).
Run recalculation (LibreOffice or Excel) before reading cached values.
"""
import os
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
import lib

OUTF = os.path.join(lib.HERE, "model_summary_final.xlsx")   # final deliverable, top of Regression/
NAVY = PatternFill("solid", fgColor="1F3864")
GEN = PatternFill("solid", fgColor="FFF2CC")
H = Font(name="Cambria", size=11, bold=True, color="FFFFFF")
TITLE = Font(name="Cambria", size=13, bold=True)
SUB = Font(name="Cambria", size=11, bold=True)
BODY = Font(name="Calibri", size=11)
INP = Font(name="Cambria", size=11, color="0000FF")
NOTE = Font(name="Cambria", size=9, italic=True)
BOLDV = Font(name="Cambria", size=11, bold=True)

_, res, scores, train, _ = lib.build_panel()          # final model: corrected, K = 2, convention B, Uganda excluded
K = lib.K_MAIN
coef = pd.read_csv(os.path.join(lib.OUT, "04_coefficients.csv")).set_index("term")
stats = pd.read_csv(os.path.join(lib.OUT, "04_fit_stats.csv")).iloc[0]
loco = pd.read_csv(os.path.join(lib.OUT, "04_loco.csv"))
fitd = pd.read_csv(os.path.join(lib.OUT, "04_training_fit.csv"))
pred = pd.read_csv(os.path.join(lib.OUT, "05_predictions_2025.csv"))
eig = pd.read_csv(os.path.join(lib.OUT, "03_pca_eigenvalues.csv"))
load = pd.read_csv(os.path.join(lib.OUT, "03_pca_loadings.csv"))
sens = pd.read_csv(os.path.join(lib.OUT, "06_sensitivity.csv"))
n = len(fitd)
last = n + 1                                            # last data row on 'Training fit'
LIN = f"LINEST('Training fit'!$H$2:$H${last},'Training fit'!$D$2:$F${last},TRUE,TRUE)"


def hdr(ws, row, labels, col0=1):
    for j, lab in enumerate(labels):
        c = ws.cell(row=row, column=col0 + j, value=lab)
        c.font, c.fill = H, NAVY
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def put(ws, ref, value, fmt="General", font=BODY, fill=None):
    c = ws[ref]
    c.value, c.number_format, c.font = value, fmt, font
    if fill is not None:
        c.fill = fill
    return c


def widths(ws, w):
    for k, v in w.items():
        ws.column_dimensions[k].width = v


wb = Workbook()
# =========================================================== Model summary
ws = wb.active
ws.title = "Model summary"
widths(ws, {"A": 34, "B": 11, "C": 12, "D": 11, "E": 11, "F": 11, "G": 11, "H": 12, "I": 80})
put(ws, "A1", "Sovereign default intensity: log λ = a + b₁·PC1 + b₂·PC2 + c·VIX + ε", font=TITLE)
put(ws, "A2", f"Final model. OLS on {n} country-years: South Africa and Egypt from CDS, Kenya generated from local yields "
              "(convention B, recovery at default). Uganda excluded. PCA on 9 macro variables over 400 country-years "
              "(Egypt debt and NPL: published values); K = 2 axes (Marchenko–Pastur); VIX not in the PCA.")
hdr(ws, 4, ["Term", "Estimate", "Std. error (OLS)", "t value", "p value", "95% CI low", "95% CI high",
            "Effect on λ of +1 unit", "Reading"])
terms = [("(Intercept)", 4), ("PC1", 3), ("PC2", 2), ("VIX", 1)]            # LINEST returns columns in reverse order
reading = {
    "(Intercept)": "Baseline log λ when PC1 = PC2 = 0 (panel average) and VIX = 0.",
    "PC1": "Institutional quality (GovEff, RuleLaw, PolStab): +1 point on the axis lowers λ by about a third. Main driver; "
           "keeps its sign and stays clearly negative when any country is left out.",
    "PC2": "Fiscal/banking stress (+Debt, −Growth, +NPL): expected positive sign, about +8% of λ per point; "
           "not significant with OLS errors (p ≈ 0.2).",
    "VIX": "Global risk aversion: +1 VIX point raises λ by about 0.7%; not significant."}
for i, (t, col) in enumerate(terms):
    r = 5 + i
    put(ws, f"A{r}", t)
    put(ws, f"B{r}", f"=INDEX({LIN},1,{col})", "0.0000")
    put(ws, f"C{r}", f"=INDEX({LIN},2,{col})", "0.0000")
    put(ws, f"D{r}", f"=B{r}/C{r}", "0.00")
    put(ws, f"E{r}", f"=TDIST(ABS(D{r}),$B$13,2)", "0.0000")
    put(ws, f"F{r}", f"=B{r}-TINV(0.05,$B$13)*C{r}", "0.000")
    put(ws, f"G{r}", f"=B{r}+TINV(0.05,$B$13)*C{r}", "0.000")
    if t != "(Intercept)":
        put(ws, f"H{r}", f"=EXP(B{r})-1", "0.0%")
    put(ws, f"I{r}", reading[t])
put(ws, "A10", "* Country-clustered standard errors are not reported: with 3 clusters and 4 coefficients the clustered covariance "
               "matrix has rank ≤ 3 and is degenerate. The leave-one-country-out test below is the honest check.", font=NOTE)

put(ws, "A11", "Fit statistics", font=SUB)
put(ws, "A12", "Observations"); put(ws, "B12", f"=COUNT('Training fit'!$H$2:$H${last})", "0")
put(ws, "A13", "Residual degrees of freedom"); put(ws, "B13", f"=INDEX({LIN},4,2)", "0")
put(ws, "A14", "Residual standard error"); put(ws, "B14", f"=INDEX({LIN},3,2)", "0.0000")
put(ws, "A15", "R²"); put(ws, "B15", f"=INDEX({LIN},3,1)", "0.0000")
put(ws, "A16", "Adjusted R²"); put(ws, "B16", "=1-(1-B15)*(B12-1)/B13", "0.0000")
put(ws, "A17", f"F statistic ({K + 1}, df)"); put(ws, "B17", f"=INDEX({LIN},4,1)", "0.00")
put(ws, "A18", "F p value"); put(ws, "B18", f"=FDIST(B17,{K + 1},B13)", "0.0E+00")

put(ws, "A20", "Validation: leave one country out (refit without the country, predict its years)", font=SUB)
hdr(ws, 21, ["Country left out", "Years", "RMSE of log λ, model", "RMSE of log λ, benchmark*", "Mean λ observed",
             "Mean λ predicted", "Ratio predicted / observed"])
TF = "'Training fit'!"
rng = lambda c: f"{TF}${c}$2:${c}${last}"
lo = loco[loco.country_left_out != "ALL (pooled)"].reset_index(drop=True)
for i, rr in lo.iterrows():
    r = 22 + i
    c = rr.country_left_out
    put(ws, f"A{r}", c)
    put(ws, f"B{r}", f'=COUNTIF({rng("A")},A{r})', "0")
    put(ws, f"C{r}", f'=SQRT(SUMPRODUCT(({rng("A")}=A{r})*({rng("H")}-LN({rng("L")}))^2)/B{r})', "0.000")
    bench = f'((SUM({rng("H")})-SUMIF({rng("A")},A{r},{rng("H")}))/($B$12-B{r}))'
    put(ws, f"D{r}", f'=SQRT(SUMPRODUCT(({rng("A")}=A{r})*({rng("H")}-{bench})^2)/B{r})', "0.000")
    put(ws, f"E{r}", f'=AVERAGEIF({rng("A")},A{r},{rng("G")})', "0.00%")
    put(ws, f"F{r}", f'=AVERAGEIF({rng("A")},A{r},{rng("L")})', "0.00%")
    put(ws, f"G{r}", f"=F{r}/E{r}", "0.00")
rL = 22 + len(lo)
put(ws, f"A{rL}", "All countries")
put(ws, f"C{rL}", f'=SQRT(SUMPRODUCT(({rng("H")}-LN({rng("L")}))^2)/$B$12)', "0.000")
put(ws, f"D{rL}", f"=SQRT(SUMPRODUCT(D22:D{rL - 1}^2*B22:B{rL - 1})/$B$12)", "0.000")
put(ws, f"A{rL + 1}", "Error reduction vs benchmark")
put(ws, f"C{rL + 1}", f"=1-C{rL}/D{rL}", "0.0%")
put(ws, f"A{rL + 2}", "* Benchmark: no variables, predicts the mean log λ of the other countries. LOCO predictions "
                      "(column L of 'Training fit') come from refits in Regression/04_regression.py.", font=NOTE)

r0 = rL + 4
put(ws, f"A{r0}", "Variance inflation factors (collinearity)", font=SUB)
for i, v in enumerate(["PC1", "PC2", "VIX"]):
    put(ws, f"A{r0 + 1 + i}", v)
    put(ws, f"B{r0 + 1 + i}", float(stats[f"VIF_{v}"]), "0.00", INP)

r1 = r0 + 5
put(ws, f"A{r1}", "Cross-check with Regression/04_regression.py (Python)", font=SUB)
hdr(ws, r1 + 1, ["Term", "Python estimate", "LINEST − Python"])
for i, (t, _) in enumerate(terms):
    r = r1 + 2 + i
    put(ws, f"A{r}", t)
    put(ws, f"B{r}", float(coef.loc[t, "estimate"]), "0.0000", INP)
    put(ws, f"C{r}", f"=B{5 + i}-B{r}", "0.0E+00")

r2 = r1 + 7
put(ws, f"A{r2}", "Takeaways", font=SUB)
red = 1 - loco.iloc[-1].rmse_log / loco.iloc[-1].rmse_log_benchmark
sD = sens[sens.variant.str.startswith("D ")].iloc[0]
red_with_uganda = 1 - sD.loco_rmse / sD.bench_rmse
ug = pd.read_csv(os.path.join(lib.OUT, "04_uganda_diagnostics.csv")).set_index("Country")
tk = [
    f"• PC1 (institutions) carries the model: −{abs(coef.loc['PC1','effect_on_lambda_of_plus1']):.0%} of λ per point, "
    f"t = {coef.loc['PC1','t_ols']:.1f}, and still {lo.set_index('country_left_out').loc['South Africa','b_PC1']:.2f} when South Africa is left out.",
    f"• R² = {stats.r2:.2f}; out-of-country error is {red:.0%} below the no-variable benchmark "
    f"(with Uganda it was only {red_with_uganda:.0%}).",
    "• PC2 now has the expected positive sign once Uganda is removed, but it is not significant; VIX is not significant either.",
    f"• Uganda is excluded because its generated λ ({ug.loc['Uganda','lam']:.1%} on average) contradicts its fundamentals (lowest debt and "
    "inflation of the four countries) and alone flipped the sign of PC2. Its 2025 λ is now predicted out of sample.",
    f"• Only 3 calibration countries, one of them generated (Kenya). {int(pred.outside_training_PC1_range.sum())} of the 25 "
    "countries in 2025 lie outside the training range of PC1: their λ is an extrapolation (see λ high).",
]
for i, line in enumerate(tk):
    put(ws, f"A{r2 + 1 + i}", line)

# =========================================================== Training fit
ws2 = wb.create_sheet("Training fit")
widths(ws2, {"A": 14, "B": 7, "C": 11, "D": 9, "E": 9, "F": 8, "G": 11, "H": 9, "I": 11, "J": 9, "K": 10, "L": 13})
hdr(ws2, 1, ["Country", "Year", "Source", "PC1", "PC2", "VIX", "λ observed", "log λ", "Fitted log λ", "Residual",
             "Fitted λ", "LOCO predicted λ"])
ws2.freeze_panes = "A2"
MS = "'Model summary'!"
fitd = fitd.sort_values(["Country", "Year"]).reset_index(drop=True)
for i, rr in fitd.iterrows():
    r = 2 + i
    fill = GEN if rr.Source.startswith("Local") else None
    src = "CDS" if rr.Source.startswith("CDS (geo") else "CDS (interp.)" if "interp" in rr.Source else "Generated (B)"
    put(ws2, f"A{r}", rr.Country, fill=fill); put(ws2, f"B{r}", int(rr.Year), fill=fill); put(ws2, f"C{r}", src, fill=fill)
    put(ws2, f"D{r}", float(rr.PC1), "0.000", fill=fill); put(ws2, f"E{r}", float(rr.PC2), "0.000", fill=fill)
    put(ws2, f"F{r}", float(rr.VIX), "0.00", fill=fill)
    put(ws2, f"G{r}", float(rr["lambda"]), "0.00%", fill=fill)
    put(ws2, f"H{r}", f"=LN(G{r})", "0.000", fill=fill)
    put(ws2, f"I{r}", f"={MS}$B$5+{MS}$B$6*D{r}+{MS}$B$7*E{r}+{MS}$B$8*F{r}", "0.000", fill=fill)
    put(ws2, f"J{r}", f"=H{r}-I{r}", "0.000", fill=fill)
    put(ws2, f"K{r}", f"=EXP(I{r})", "0.00%", fill=fill)
    put(ws2, f"L{r}", float(np.exp(rr.loco_pred_log_lambda)), "0.00%", INP, fill)
put(ws2, f"A{last + 2}", "Yellow rows: λ generated from local-currency yields (South Africa mapping, convention B). "
                          "Blue: values from Python (LOCO refits).", font=NOTE)

# =========================================================== Predictions 2025
ws3 = wb.create_sheet("Predictions 2025")
widths(ws3, {"A": 18, "B": 9, "C": 9, "D": 8, "E": 12, "F": 11, "G": 10, "H": 13, "I": 12, "J": 13, "K": 16, "L": 14})
put(ws3, "A1", "Predicted λ for all 25 countries, 2025 (formulas use the coefficients on Model summary)",
    font=Font(name="Cambria", size=12, bold=True))
put(ws3, "A2", "Upper bound: 95% one-sided prediction bound (1.645 = 95% normal quantile), λ_high = exp(fit + 1.645·σ·√(1 + x₀ᵀ(XᵀX)⁻¹x₀)); "
               "leverage term computed from the training design. Uganda (excluded) is predicted out of sample.")
hdr(ws3, 4, ["Country", "PC1", "PC2", "VIX", "Predicted log λ", "Predicted λ", "1-year PD", "x₀ᵀ(XᵀX)⁻¹x₀",
             "λ high (95%, one-sided)", "Observed λ 2025", "In training?", "PC1 outside training range?"])
ws3.freeze_panes = "A5"
for i, rr in pred.reset_index(drop=True).iterrows():
    r = 5 + i
    fill = GEN if rr.Country == "Uganda" else None
    put(ws3, f"A{r}", rr.Country, fill=fill)
    put(ws3, f"B{r}", float(rr.PC1), "0.000", fill=fill); put(ws3, f"C{r}", float(rr.PC2), "0.000", fill=fill)
    put(ws3, f"D{r}", float(rr.VIX), "0.00", fill=fill)
    put(ws3, f"E{r}", f"={MS}$B$5+{MS}$B$6*B{r}+{MS}$B$7*C{r}+{MS}$B$8*D{r}", "0.000", fill=fill)
    put(ws3, f"F{r}", f"=EXP(E{r})", "0.00%", fill=fill)
    put(ws3, f"G{r}", f"=1-EXP(-F{r})", "0.00%", fill=fill)
    put(ws3, f"H{r}", float(rr.h0), "0.000", INP, fill)
    put(ws3, f"I{r}", f"=EXP(E{r}+1.645*{MS}$B$14*SQRT(1+H{r}))", "0.00%", fill=fill)
    if not pd.isna(rr.observed_lambda_2025):
        put(ws3, f"J{r}", float(rr.observed_lambda_2025), "0.00%", INP, fill)
    put(ws3, f"K{r}", "yes" if rr.in_training else ("no (excluded)" if rr.Country == "Uganda" else ""), fill=fill)
    put(ws3, f"L{r}", f'=IF(OR(B{r}<MIN({rng("D")}),B{r}>MAX({rng("D")})),"yes","")', fill=fill)
put(ws3, f"A{5 + len(pred) + 1}", "Uganda: observed column is its generated λ (convention B), shown for comparison only. "
                                  "Rows ordered by predicted λ at the time of writing.", font=NOTE)

# =========================================================== PCA axes
ws4 = wb.create_sheet("PCA axes")
widths(ws4, {"A": 40, "B": 11, "C": 11, "D": 12, "E": 9, "F": 16})
hdr(ws4, 1, ["Axis", "Eigenvalue", "% variance", "Cumulative %", "Kaiser", "Marchenko–Pastur"])
for i, rr in eig.iterrows():
    r = 2 + i
    put(ws4, f"A{r}", rr.axis); put(ws4, f"B{r}", float(rr.eigenvalue), "0.000")
    put(ws4, f"C{r}", f"=B{r}/9", "0.0%"); put(ws4, f"D{r}", f"=SUM($B$2:B{r})/9", "0.0%")
    put(ws4, f"E{r}", f'=IF(B{r}>1,"keep","")'); put(ws4, f"F{r}", f'=IF(B{r}>$B$12,"keep","")')
put(ws4, "A12", "MP threshold (1+√(9/400))²"); put(ws4, "B12", "=(1+SQRT(9/400))^2", "0.000")
put(ws4, "A13", "Axes kept (Marchenko–Pastur)"); put(ws4, "B13", '=COUNTIF(F2:F10,"keep")', "0")
hdr(ws4, 15, ["Variable", "Corr. PC1", "Corr. PC2", "Eigenvector PC1", "Eigenvector PC2"])
names_long = {v: k for k, v in lib.MACRO.items()}
for i, rr in load.iterrows():
    r = 16 + i
    put(ws4, f"A{r}", names_long[rr.variable])
    for col, val in [("B", rr.corr_PC1), ("C", rr.corr_PC2)]:
        put(ws4, f"{col}{r}", float(val), "0.00", BOLDV if abs(val) >= 0.5 else BODY)
    put(ws4, f"D{r}", float(rr.eigvec_PC1), "0.000"); put(ws4, f"E{r}", float(rr.eigvec_PC2), "0.000")
put(ws4, "A26", "Egypt: public debt (IMF WEO) and NPL (World Bank GFDD, Central Bank of Egypt) replace the column-mean fill. "
                "Axis signs aligned on the original R run.", font=NOTE)

# =========================================================== Robustness
ws5 = wb.create_sheet("Robustness")
widths(ws5, {"A": 46, **{c: 10 for c in "BCDEFGHIJKLMNOPQRS"}})
put(ws5, "A1", "One change at a time (Regression/06_sensitivity.py). E is the final model.", font=SUB)
cols = ["Variant", "n", "Countries", "b₁ (PC1)", "b₂ (PC2)", "b₃ (PC3)", "c (VIX)", "σ", "R²",
        "LOCO RMSE model", "LOCO RMSE benchmark", "Error reduction", "b₁ without S. Africa",
        "λ 2025 Kenya", "λ 2025 Egypt", "λ 2025 Uganda", "λ 2025 Nigeria", "λ 2025 Mali", "λ 2025 DR Congo"]
hdr(ws5, 3, cols)
for i, rr in sens.iterrows():
    r = 4 + i
    bold = rr.variant.startswith("E ")
    fnt = Font(name="Cambria", size=11, color="0000FF", bold=bold)
    put(ws5, f"A{r}", rr.variant, font=Font(name="Calibri", size=11, bold=bold))
    vals = [("B", rr.n, "0"), ("C", rr.countries, "0"), ("D", rr.b_PC1, "0.000"), ("E", rr.b_PC2, "0.000"),
            ("F", rr.b_PC3, "0.000"), ("G", rr.b_VIX, "0.0000"), ("H", rr.sigma, "0.000"), ("I", rr.r2, "0.000"),
            ("J", rr.loco_rmse, "0.000"), ("K", rr.bench_rmse, "0.000"), ("M", rr.b_PC1_without_SA, "0.000"),
            ("N", rr["lambda25_Kenya"], "0.0%"), ("O", rr["lambda25_Egypt"], "0.0%"), ("P", rr["lambda25_Uganda"], "0.0%"),
            ("Q", rr["lambda25_Nigeria"], "0.0%"), ("R", rr["lambda25_Mali"], "0.0%"),
            ("S", rr["lambda25_Congo, Dem. Rep."], "0.0%")]
    for col, v, fmt in vals:
        if not pd.isna(v):
            put(ws5, f"{col}{r}", float(v), fmt, fnt)
    put(ws5, f"L{r}", f"=1-J{r}/K{r}", "0.0%", Font(name="Calibri", size=11, bold=bold))

# =========================================================== Notes
ws6 = wb.create_sheet("Notes")
ws6.column_dimensions["A"].width = 120
notes = [
    "Final model of the default intensity λ (Bank of Africa project). Produced by Regression/07_excel.py from the outputs of steps 01-06.",
    "Black = formula; blue = value computed in Python (LOCO refits, leverage, VIF, PCA, robustness); yellow rows = generated λ.",
    "Coefficients, OLS standard errors, σ, R² and F are computed in the sheet with LINEST on 'Training fit' (cross-check against Python on Model summary).",
    "λ: South Africa and Egypt from 5y CDS (annual level = geometric midpoint √(min·max), λ = s/LGD, LGD = 60%; Egypt 2020-21 interpolated).",
    "Kenya: generated spread s = 0.826 + 0.441·z (South Africa mapping, lambda_panel.xlsx), converted to λ with recovery paid at default "
    "(Docs/lambda_eurobond_accurate.pdf): exp(-(r+s)T) = exp(-(r+λ)T) + Rλ/(r+λ)·(1 - exp(-(r+λ)T)), T = 5, R = 0.4, r = US 5y Treasury.",
    f"Uganda excluded: its generated λ ({ug.loc['Uganda','lam']:.1%} on average, highest of the sample) contradicts its fundamentals (lowest debt and inflation) "
    "and on its own reversed the sign of PC2; see Regression/results/04_uganda_diagnostics.csv.",
    "Egypt public debt and NPL: published values replace the column-mean fill of Donnees_completes1.xlsx (sources in Regression/inputs/SOURCES.md).",
    "PCA: normalised, 9 macro variables, 400 country-years (25 countries × 2010-2025); K = 2 axes kept by the Marchenko-Pastur threshold (1+√(p/n))².",
    "All λ are risk-neutral (they include a risk premium). PD (1 year) = 1 - exp(-λ). λ predicted = exp(fit), i.e. the median; mean = ×exp(σ²/2).",
    "Clustered standard errors are not reported (3 clusters < 4 coefficients). OLS p values overstate precision because years of a country are correlated.",
    "Not reproducible from the folder yet: the generated spreads s (needs the US expected-inflation series used, likely FRED T5YIE, and South African local yields).",
]
for i, t in enumerate(notes):
    put(ws6, f"A{i + 1}", t)
    ws6[f"A{i + 1}"].alignment = Alignment(wrap_text=True, vertical="top")

wb.save(OUTF)
print("  -> model_summary_final.xlsx (top of Regression/; recalculate before reading values)")
