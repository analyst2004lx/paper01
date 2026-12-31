"""E5：STRC 与 GR 的完工时间差距（左）和算法耗时倍数（右）。

读 STRC_v4/experiments/{expanded,pub_layouts}/e5_cross_curve.csv，四个实例各 10 个随机种子。
"""
from __future__ import annotations

import csv
import os
import statistics as st

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.abspath(os.path.join(HERE, "..", "..", "STRC_v4", "experiments"))
OUT = os.path.join(HERE, "fig_strc_e5_CN_04")

from _cjk_mpl import setup_cjk  # noqa: E402

setup_cjk()

INSTANCES = [("example_3x3x2", "小例"), ("congested_8x4x4", "拥堵例"),
             ("G4M5", "G4M5"), ("G5M8", "G5M8")]
BUDGETS = [0.2, 1.0, 2.0]
COLORS = ["#f3c9a8", "#dd8a52", "#a8491a"]


def _gap(r) -> float:
    """STRC 的完工时间比 GR 长出的百分比。"""
    strc, gr = float(r["R2_makespan"]), float(r["R0_makespan"])
    return 100 * (strc - gr) / gr


def _ratio(r) -> float:
    return float(r["R0_wall_ms"]) / float(r["R2_wall_ms"])


def main() -> None:
    rows = []
    for batch in ("expanded", "pub_layouts"):
        with open(os.path.join(EXP, batch, "e5_cross_curve.csv"), encoding="utf-8") as fh:
            rows += list(csv.DictReader(fh))

    fig, (ax_gap, ax_time) = plt.subplots(1, 2, figsize=(7.2, 2.9))
    for k, b in enumerate(BUDGETS):
        x = [i + (k - 1) * 0.27 for i in range(len(INSTANCES))]
        cells = [[r for r in rows if r["instance"] == name and float(r["budget_sec"]) == b]
                 for name, _ in INSTANCES]
        assert all(len(c) == 10 for c in cells), [len(c) for c in cells]
        gaps = [st.mean(map(_gap, c)) for c in cells]
        ratios = [st.median(map(_ratio, c)) for c in cells]
        print(f"{b:g}s", [round(v, 1) for v in gaps], [round(v) for v in ratios])
        style = dict(width=0.25, color=COLORS[k], edgecolor="#333333",
                     linewidth=0.5, label=f"{b:g} s")
        ax_gap.bar(x, gaps, **style)
        ax_time.bar(x, ratios, **style)
        for xi, g, q in zip(x, gaps, ratios):
            ax_gap.text(xi, g + 0.6, f"{g:.0f}", ha="center", va="bottom", fontsize=6.5)
            ax_time.text(xi, q * 1.06, f"{q:.0f}", ha="center", va="bottom", fontsize=6.5)

    ax_gap.set_ylabel("STRC 比 GR 长出的比例 (%)", fontsize=8)
    ax_gap.set_ylim(0, 46)
    ax_gap.set_title("(a) 完工时间的差距", fontsize=9)
    ax_time.set_yscale("log")
    ax_time.set_ylim(10, 3000)
    ax_time.set_ylabel("GR 耗时为 STRC 的倍数", fontsize=8)
    ax_time.set_title("(b) 算法耗时的倍数", fontsize=9)
    for ax in (ax_gap, ax_time):
        ax.set_xticks(range(len(INSTANCES)))
        ax.set_xticklabels([label for _, label in INSTANCES], fontsize=8)
        ax.tick_params(axis="y", labelsize=7.5)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    ax_time.legend(title="GR 时间预算", fontsize=7, title_fontsize=7,
                   frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT + ".pdf")
    fig.savefig(OUT + ".png", dpi=200)
    print("wrote", OUT + ".pdf")


if __name__ == "__main__":
    main()
