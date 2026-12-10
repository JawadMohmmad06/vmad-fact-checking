"""Exports the result charts and tables used in the talk to presentation/figures and presentation/results.
Run from the repo root:  python presentation/make_charts.py   (needs matplotlib)
"""
import csv, json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
FIG, RES = ROOT / "presentation/figures", ROOT / "presentation/results"
FIG.mkdir(parents=True, exist_ok=True); RES.mkdir(parents=True, exist_ok=True)
S = json.load(open(ROOT / "vmad/report_full/stats.json"))
AU = json.load(open(ROOT / "vmad/report_full/aurc_ci.json"))["aurc"]
MM = json.load(open(ROOT / "vmad/multimodal/mm_results.json"))
NAVY, TEAL, ORANGE, GREY, SLATE = "#16213D", "#0F8A8A", "#E8A33B", "#8A93A3", "#5B7A99"
plt.rcParams.update({"font.family": "Helvetica", "font.size": 12, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": GREY})

def bars(fname, labels, values, colors, title, fmt="{:.1f}%", ymax=None):
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=200)
    b = ax.bar(labels, values, color=colors, width=0.6)
    for r, v in zip(b, values):
        ax.text(r.get_x() + r.get_width() / 2, v, fmt.format(v), ha="center", va="bottom", fontsize=13, color=NAVY)
    ax.set_title(title, loc="left", color=NAVY, fontsize=13)
    ax.set_ylim(0, ymax or max(values) * 1.15); ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    fig.tight_layout(); fig.savefig(FIG / fname); plt.close(fig)

bars("accuracy_448.png", ["D2D/ED2D impl.", "V-MAD (forced)", "V-MAD (answered)"],
     [100 * S["A"]["acc"], 100 * S["D"]["acc"], 100 * S["E"]["selective_acc"]], [GREY, TEAL, ORANGE],
     "Accuracy on 448 Snopes25 claims (%)", ymax=105)
bars("confident_errors_448.png", ["D2D/ED2D impl.", "V-MAD, must answer", "V-MAD, may abstain"],
     [S["A"]["confident_errors"] + 1, S["D"]["confident_errors"], S["E"]["confident_errors"]], [GREY, TEAL, ORANGE],
     "Confident (answered) wrong verdicts", fmt="{:.0f}")
p = S["paired"]
bars("paired_outcomes_448.png", ["Both right", "Only V-MAD", "Only baseline", "Both wrong"],
     [p["both_right"], p["vmad_only_right"], p["baseline_only_right"], p["both_wrong"]], [SLATE, TEAL, GREY, NAVY],
     "Paired outcomes (exact McNemar p = 1.5e-20)", fmt="{:.0f}")

t, i = MM["text_only"], MM["with_image"]
fig, ax = plt.subplots(figsize=(7, 4.2), dpi=200)
labs = ["Accuracy (forced)", "Accuracy on answered", "Claims answered"]
tv, iv = [t["accuracy"], t["acc_answered"], t["coverage"]], [i["accuracy"], i["acc_answered"], i["coverage"]]
x = range(len(labs))
for off, vals, col, name in ((-0.18, tv, GREY, "Text only"), (0.18, iv, ORANGE, "With image")):
    b = ax.bar([k + off for k in x], vals, 0.36, color=col, label=name)
    for r, v in zip(b, vals):
        ax.text(r.get_x() + r.get_width() / 2, v, f"{v:.1f}", ha="center", va="bottom", fontsize=11, color=NAVY)
ax.set_xticks(list(x)); ax.set_xticklabels(labs); ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_ylim(0, 110); ax.legend(frameon=False, loc="upper right", ncol=2)
ax.set_title(f"Multimodal pilot: {i['n']} image claims, same evidence (%)", loc="left", color=NAVY, fontsize=13)
fig.tight_layout(); fig.savefig(FIG / "multimodal_pilot.png"); plt.close(fig)

with open(RES / "main_results_448.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["system", "coverage_%", "accuracy_%", "acc_CI_low", "acc_CI_high", "macro_F1", "confident_errors", "tokens_per_claim", "llm_calls_per_claim"])
    w.writerow(["D2D/ED2D implementation", 100, round(100 * S["A"]["acc"], 1), round(100 * S["A"]["acc_ci"][0], 1), round(100 * S["A"]["acc_ci"][1], 1), round(100 * S["A"]["macroF1"], 1), "198 (+1 failed)", 95652, 30])
    w.writerow(["V-MAD forced", 100, round(100 * S["D"]["acc"], 1), round(100 * S["D"]["acc_ci"][0], 1), round(100 * S["D"]["acc_ci"][1], 1), round(100 * S["D"]["macroF1"], 1), 76, 5029, 5])
    w.writerow(["V-MAD with abstention", 69.6, "91.7 on answered", "", "", "", 26, 5029, 5])
with open(RES / "aurc_448.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["score", "AURC", "CI_low", "CI_high"])
    for k, name in (("A_margin", "Baseline judge-score margin"), ("D_confidence", "V-MAD judge confidence"), ("D_evidence", "V-MAD evidence coverage")):
        w.writerow([name, round(AU[k]["point"], 3), round(AU[k]["ci"][0], 3), round(AU[k]["ci"][1], 3)])
with open(RES / "multimodal_pilot.csv", "w", newline="") as f:
    w = csv.writer(f); keys = list(t.keys())
    w.writerow(["arm"] + keys)
    for name, d in (("original full run", MM["original_full_run"]), ("text only", t), ("with image", i)):
        w.writerow([name] + [d[k] for k in keys])
print("charts and tables written")
