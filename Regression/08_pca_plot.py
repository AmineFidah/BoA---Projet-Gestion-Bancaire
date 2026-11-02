"""Step 8: correlation circle of the final model's PCA, Dim 1 vs Dim 2 (the K = 2 axes kept).

Same reading as Regression_Deprecated/pca_var_dim12.png (FactoMineR / factoextra) but for the PCA actually used
by the final model (Egypt debt and NPL corrected). Arrow = correlation of the variable with
each axis; colour = contribution of the variable to the Dim 1-2 plane (%), computed as in
factoextra: contrib_j = (mu1 * 100 v_j1^2 + mu2 * 100 v_j2^2) / (mu1 + mu2).
Writes Regression/pca_var_dim12_final.png (top of the folder).
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, Normalize
import lib

_, res, _, _, _ = lib.build_panel()                    # corrected Egypt data, axes oriented as in R
mu = res["eig"]
coord = res["var_coord"][:, :2]
contrib_k = 100 * res["V"][:, :2] ** 2                 # % contribution of each variable to each axis
contrib = (contrib_k * mu[:2]).sum(1) / mu[:2].sum()
pct = 100 * mu / mu.sum()

# single-hue sequential ramp (light -> dark blue): low contribution = light, high = dark
cmap = LinearSegmentedColormap.from_list("blue_seq", ["#86b6ef", "#3987e5", "#256abf", "#104281"])
norm = Normalize(vmin=0, vmax=np.ceil(contrib.max() / 5) * 5)
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e6e5e1"

fig, ax = plt.subplots(figsize=(7.6, 7.2), dpi=150)
fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
t = np.linspace(0, 2 * np.pi, 400)
ax.plot(np.cos(t), np.sin(t), color="#b5b4ae", lw=1)
ax.axhline(0, color=INK2, lw=0.8, ls=(0, (4, 3))); ax.axvline(0, color=INK2, lw=0.8, ls=(0, (4, 3)))
for v in (-1, -0.5, 0.5, 1):
    ax.axhline(v, color=GRID, lw=0.6, zorder=0); ax.axvline(v, color=GRID, lw=0.6, zorder=0)

# label placement: radial offset beyond the arrow tip; nudges for the near-identical GovEff/RuleLaw pair
nudge = {"GovEff": (0.0, -0.07), "RuleLaw": (0.0, 0.05), "PolStab": (-0.16, 0.09), "Reserves": (-0.05, 0.06),
         "Inflation": (0.03, -0.07), "NPL": (0.0, 0.04), "CurrAcc": (0.0, -0.02)}
order = np.argsort(contrib)                             # draw the strongest arrows last (on top)
for j in order:
    name = lib.SHORT[j]
    x, y = coord[j]
    col = cmap(norm(contrib[j]))
    ax.annotate("", xy=(x, y), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color=col, lw=2, mutation_scale=12, shrinkA=0, shrinkB=0))
    r = np.hypot(x, y)
    lx, ly = x + 0.09 * x / r, y + 0.09 * y / r
    dx, dy = nudge.get(name, (0, 0))
    ha = "left" if x > 0.05 else "right" if x < -0.05 else "center"
    ax.text(lx + dx, ly + dy, name, ha=ha, va="center", fontsize=10.5, color=INK,
            bbox=dict(boxstyle="round,pad=0.15", fc="#fcfcfb", ec="none", alpha=0.85))

ax.set_xlim(-1.18, 1.42); ax.set_ylim(-1.12, 1.12); ax.set_aspect("equal")
ax.set_xlabel(f"Dim 1 ({pct[0]:.1f}%)  —  institutions", color=INK, fontsize=11)
ax.set_ylabel(f"Dim 2 ({pct[1]:.1f}%)  —  fiscal / banking stress", color=INK, fontsize=11)
ax.set_xticks([-1, -0.5, 0, 0.5, 1]); ax.set_yticks([-1, -0.5, 0, 0.5, 1])
ax.tick_params(colors=INK2, labelsize=9, length=0)
for s in ax.spines.values():
    s.set_visible(False)
ax.set_title("Variables – Dim 1 vs Dim 2 (final model, Egypt corrected)", loc="left", color=INK, fontsize=13, pad=12)
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02)
cb.set_label("Contribution to Dim 1–2 (%)", color=INK2, fontsize=9.5)
cb.outline.set_visible(False); cb.ax.tick_params(colors=INK2, labelsize=8.5, length=0)
fig.text(0.02, 0.012, f"Normalised PCA, 9 macro variables, 400 country-years (25 countries, 2010–2025).\n"
         f"Axes kept by Marchenko–Pastur: eigenvalues {mu[0]:.2f} and {mu[1]:.2f} > threshold {lib.mp_threshold(400, 9):.3f}.",
         fontsize=8, color=INK2, va="bottom")
fig.tight_layout(rect=(0, 0.05, 1, 1))
out = os.path.join(lib.HERE, "pca_var_dim12_final.png")   # final deliverable, top of Regression/
fig.savefig(out, facecolor=fig.get_facecolor())
print("  contributions to Dim 1-2 (%):", dict(zip(lib.SHORT, np.round(contrib, 1))))
print("  -> pca_var_dim12_final.png (top of Regression/)")
