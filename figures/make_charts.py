"""Result figures from results/summary.json -> figures/results_quality.png, figures/results_cost.png"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
res = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results"
S = json.loads((res / "summary.json").read_text())

SYS = [("baseline", "Single-agent\nbaseline"), ("ma_no_judge", "MA w/o\nPredictor+Judge"),
       ("ma_no_verifier", "MA w/o\nVerifier"), ("multiagent", "Full\nmulti-agent")]
SYS = [(k, l) for k, l in SYS if k in S]
COL = {"baseline": "#8C8C8C", "ma_no_judge": "#A9C6E8", "ma_no_verifier": "#5B8FC9", "multiagent": "#1F4E79"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

# --- quality: grouped bars
metrics = [("accuracy_all", "Accuracy\n(all 40)"), ("faithfulness", "Faithfulness"),
           ("ctx_precision", "Context\nprecision"), ("cite_precision", "Citation\nprecision"),
           ("abstain_unanswerable", "Correct\nabstention")]
fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=220)
w = 0.8 / len(SYS)
for i, (k, lab) in enumerate(SYS):
    vals = [S[k][m] or 0 for m, _ in metrics]
    xs = [j + (i - (len(SYS) - 1) / 2) * w for j in range(len(metrics))]
    bars = ax.bar(xs, vals, w * 0.92, color=COL[k], label=lab.replace("\n", " "))
    for x, v in zip(xs, vals):
        ax.text(x, v + 0.015, f"{v:.2f}", ha="center", va="bottom", fontsize=6.3, rotation=90)
ax.set_xticks(range(len(metrics)), [l for _, l in metrics])
ax.set_ylim(0, 1.18)
ax.set_ylabel("score (0-1)")
ax.yaxis.grid(True, color="#E5E5E5"); ax.set_axisbelow(True)
ax.legend(ncol=len(SYS), fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.13))
plt.tight_layout()
plt.savefig(ROOT / "figures" / "results_quality.png", facecolor="white")

# --- cost: latency and tokens
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.4), dpi=220)
for ax, (m, lab) in zip(axs, [("latency_s", "Mean latency per query (s)"), ("tokens", "Mean tokens per query")]):
    vals = [S[k][m] for k, _ in SYS]
    ax.barh([l.replace("\n", " ") for _, l in SYS], vals, color=[COL[k] for k, _ in SYS])
    for y, v in enumerate(vals):
        ax.text(v, y, f" {v:,.1f}" if m == "latency_s" else f" {v:,.0f}", va="center", fontsize=7.5)
    ax.set_title(lab, fontsize=9)
    ax.set_xlim(0, max(vals) * 1.25)
    ax.xaxis.grid(True, color="#E5E5E5"); ax.set_axisbelow(True)
plt.tight_layout()
plt.savefig(ROOT / "figures" / "results_cost.png", facecolor="white")
print("saved figures")
