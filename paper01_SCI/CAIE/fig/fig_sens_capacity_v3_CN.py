# -*- coding: utf-8 -*-
"""机器节点容量敏感性（v3 中文版），输出 fig_sens_capacity_v3_CN。

读 pdcs_new/output/sens_c{1..10,inf}.csv（与 tab:sens 同一协议）。两联（S11、S21），
纵轴为 PDCS 相对 OL、TS 的 C_max 降幅（正值更好）；AE 各取值上都稳定显著，由正文交代，
不入图。点填充 = 该组 10 个种子未校正 Wilcoxon p<0.05：本图看效应量形状，对全部中间取值
做 Holm 会掩盖图要展示的走势；tab:sens 仍只报 c∈{1,2,∞} 并做 Holm。

运行：py fig_sens_capacity_v3_CN.py   （在 paper01_SCI/CAIE/fig 下）
"""
from __future__ import annotations

import csv
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PDCS = os.path.abspath(os.path.join(HERE, "..", "..", "..", "pdcs_new"))
sys.path.insert(0, HERE)
sys.path.insert(0, PDCS)

from _style import FS_ANNOT, FS_LEG, mean, plt, save, sem, use_cjk  # noqa: E402
from algorithm.stats import wilcoxon_signed_rank  # noqa: E402

use_cjk()

OUT = os.path.join(PDCS, "output")
CAPS = [str(i) for i in range(1, 11)] + ["inf"]
XPOS = {str(i): float(i) for i in range(1, 11)}
XPOS["inf"] = 11.6
CASES = [("A funnel", "S11"), ("A high", "S21")]
SERIES = [("B0", "相对 OL", "#08519c", "o", "-"),
          ("B0+", "相对 TS", "#d95f02", "s", "--")]
ALPHA = 0.05
PLATEAU = (5.6, 10.4)


def load_cap(cap: str):
    path = os.path.join(OUT, "sens_c%s.csv" % cap)
    if not os.path.isfile(path):
        raise SystemExit("缺少 %s" % path)
    by = defaultdict(lambda: defaultdict(dict))
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by[r["case"]][r["arm"]][int(r["seed"])] = float(r["makespan"])
    return by


def cell_cut(by_case, arm: str):
    """PDCS 相对 arm 的降幅（%，正值更好）、均值标准误、未校正 p。"""
    seeds = sorted(set(by_case[arm]) & set(by_case["B2"]))
    xa = [by_case[arm][s] for s in seeds]
    xb = [by_case["B2"][s] for s in seeds]
    cut = [(x - y) / x for x, y in zip(xa, xb)]
    p = wilcoxon_signed_rank(xb, xa)["p_value"]
    return 100.0 * mean(cut), 100.0 * sem(cut), float(p)


def break_marks(ax, x: float) -> None:
    """x 轴断开符号 //，画在坐标轴上（x 为数据坐标，y 为轴坐标）。"""
    tr = ax.get_xaxis_transform()
    for dx in (-0.12, 0.12):
        ax.plot([x + dx - 0.12, x + dx + 0.12], [-0.03, 0.03], color="#444444",
                linewidth=0.9, transform=tr, clip_on=False, zorder=5)


def main() -> None:
    loaded = {cap: load_cap(cap) for cap in CAPS}
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.45), sharey=True)
    for ax, (case, title) in zip(axes, CASES):
        ax.axvspan(*PLATEAU, color="#f0f0f0", zorder=0)
        ax.axvline(2.0, color="#999999", linewidth=0.8, linestyle=":", zorder=1)
        ax.axhline(0.0, color="#444444", linewidth=0.7, zorder=2)
        for arm, lab, colour, marker, ls in SERIES:
            pts = [(XPOS[c],) + cell_cut(loaded[c][case], arm) for c in CAPS]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            ax.plot(xs, ys, ls, color=colour, linewidth=1.2,
                    label=lab if title == "S11" else None, zorder=3)
            ax.errorbar(xs, ys, yerr=[p[2] for p in pts], fmt="none", ecolor=colour,
                        elinewidth=0.8, capsize=1.6, capthick=0.8, alpha=0.7, zorder=3)
            for x, y, _, pv in pts:
                ax.plot([x], [y], marker, color=colour, markersize=4.4,
                        markerfacecolor=colour if pv < ALPHA else "white",
                        markeredgecolor=colour, markeredgewidth=1.0, zorder=4)
        ax.set_title("布局 %s" % title, fontsize=8.5)
        ax.set_xlabel("机器节点容量 $c$")
        ax.set_xticks(list(range(1, 11)) + [XPOS["inf"]])
        ax.set_xticklabels([str(i) for i in range(1, 11)] + [r"$\infty$"])
        ax.set_xlim(0.5, 12.1)
        break_marks(ax, 11.0)
    ymin = min(ax.get_ylim()[0] for ax in axes)
    for ax in axes:
        ax.set_ylim(bottom=ymin - 3.0)
        y = ax.get_ylim()[0] + 0.8
        ax.text(2.12, y, "对照点", fontsize=FS_ANNOT, color="#666666",
                va="bottom", ha="left")
        ax.text(sum(PLATEAU) / 2, y, "趋于平台", fontsize=FS_ANNOT,
                color="#666666", va="bottom", ha="center")
    axes[0].set_ylabel("$C_{\\max}$ 降幅（%）")
    handles, labs = axes[0].get_legend_handles_labels()
    fig.tight_layout(rect=(0.0, 0.10, 1.0, 1.0))
    fig.legend(handles, labs, loc="lower center", ncol=2, fontsize=FS_LEG,
               handlelength=2.0, frameon=False, bbox_to_anchor=(0.5, 0.0))
    save(fig, "fig_sens_capacity_v3_CN")


if __name__ == "__main__":
    main()
