"""Figure 4: held-back tests. Included studies are shown with refused topics counted as missed
(counts of listed included studies from data/benchmark; reports/fidelity-*.json)."""
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
BLUE, INK, MUTE, GRID = "#2a78d6", "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTE, "text.color": INK, "xtick.color": MUTE, "savefig.dpi": 400})
M = [("Strategies translated", [(10, 18), (24, 32), (29, 33)]),
     ("Met all three topic\nconditions of the contract", [(3, 18), (19, 32), (22, 33)]),
     ("Included studies found\n(refused topics = missed)", [(145, 501), (528, 732), (869, 926)])]
labs = ["Test 1\n(intervention)", "Test 2\n(diagnostic)", "Test 3\n(diagnostic, sealed)"]
fig, axs = plt.subplots(1, 3, figsize=(7, 2.8), sharey=True)
for ax, (title, values) in zip(axs, M):
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.tick_params(left=False); ax.grid(axis="x", color=GRID, lw=.7); ax.set_axisbelow(True); ax.set_title(title, fontsize=8.5)
    for i, (k, n) in enumerate(values):
        y = 2 - i; p = 100 * k / n
        ax.barh(y, p, height=.5, color=BLUE)
        ax.text(p / 2 if p > 45 else p + 3, y, f"{k}/{n}", va="center", ha="center" if p > 45 else "left", color="white" if p > 45 else INK, fontsize=8)
    ax.set_xlim(0, 102); ax.set_xticks([0, 50, 100]); ax.set_xlabel("%")
axs[0].set_yticks([2, 1, 0]); axs[0].set_yticklabels(labs)
fig.tight_layout(w_pad=1.2)
fig.savefig(Path(__file__).resolve().parents[1] / "figures/figure4_heldout.png", bbox_inches="tight")
