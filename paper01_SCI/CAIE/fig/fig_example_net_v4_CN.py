# -*- coding: utf-8 -*-
"""逐车规划派遣示例的路网示意（中文，配合第 4 章运输规划器示例）。

任务 J1：M1->M2，就绪 8，c=2；标出各 AGV 在规划该任务前的位置与可用时刻。本图不含实验数据。
v4：A2 的行程沿走廊画成 M1->J、J->v_in 两段，并标出占用时段；fig_example_net_CN.* 供 v3 使用，保留不动。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

from _style import use_cjk  # noqa: E402

use_cjk()
plt.rcParams["figure.dpi"] = 200

C_EDGE = "#5a5a5a"
C_A = {"A1": "#9ecae1", "A2": "#fdae6b", "A3": "#74c476"}

POS = {"vin": (0.0, 0.0), "J": (3.0, 0.0), "M1": (5.2, 1.3), "M2": (5.2, -1.3)}
LABEL = {"vin": "$v_{\\mathrm{in}}$\n毛坯库", "J": "J\n路口", "M1": "M1", "M2": "M2"}
EDGES = [("vin", "J", 2), ("J", "M1", 2), ("J", "M2", 4)]


def node(ax, key, w=1.15, h=0.75, fc="white"):
    x, y = POS[key]
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle="round,pad=0.02,rounding_size=0.12",
                                facecolor=fc, edgecolor=C_EDGE, lw=0.9, zorder=3))
    ax.text(x, y, LABEL[key], ha="center", va="center", fontsize=8, zorder=4,
            linespacing=1.1)


def agv_tag(ax, x, y, name, text):
    ax.text(x, y, f"{name}：{text}", ha="left", va="center", fontsize=7.3,
            bbox=dict(boxstyle="round,pad=0.25", facecolor=C_A[name],
                      edgecolor="none"), zorder=5)


def main() -> None:
    fig, ax = plt.subplots(figsize=(4.6, 2.5))
    ax.set_xlim(-1.0, 8.6)
    ax.set_ylim(-2.3, 2.4)
    ax.set_aspect("equal")
    ax.axis("off")

    for a, b, tau in EDGES:
        (x0, y0), (x1, y1) = POS[a], POS[b]
        ax.plot([x0, x1], [y0, y1], color=C_EDGE, lw=1.6, zorder=1)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        dy = 0.22 if a == "vin" else 0.0
        dx = -0.32 if b == "M1" else (-0.32 if b == "M2" else 0.0)
        ax.text(mx + dx, my + dy, f"{tau}", ha="center", va="center", fontsize=8,
                bbox=dict(boxstyle="round,pad=0.12", facecolor="white",
                          edgecolor="none"), zorder=2)

    for k in POS:
        node(ax, k)

    agv_tag(ax, -0.85, -0.85, "A1", "停于 $v_{\\mathrm{in}}$，可用时刻 4")
    agv_tag(ax, 5.9, 1.3, "A3", "停于 M1，可用时刻 4")
    agv_tag(ax, -0.85, 2.1, "A2", "时刻 7 驶出 M1，经 J 于时刻 11 回到 $v_{\\mathrm{in}}$")
    def a2_leg(p, q, label, lpos):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=8,
                                     color=C_A["A2"], lw=1.4, shrinkA=0,
                                     shrinkB=0, zorder=2))
        ax.text(*lpos, label, ha="center", va="center", fontsize=6.8,
                color="#c26a1b", zorder=5)

    a2_leg((4.73, 0.70), (3.69, 0.08), "$[7,9)$", (4.55, 0.18))
    a2_leg((2.35, -0.27), (0.62, -0.27), "$[9,11)$", (1.5, -0.52))

    ax.add_patch(FancyArrowPatch((POS["M1"][0] + 0.45, POS["M1"][1] - 0.42),
                                 (POS["M2"][0] + 0.45, POS["M2"][1] + 0.42),
                                 connectionstyle="arc3,rad=-0.35", arrowstyle="-|>",
                                 mutation_scale=9, color="black", lw=1.0,
                                 linestyle="--", zorder=2))
    ax.text(6.15, 0.0, "任务 J1：M1$\\to$M2\n就绪时刻 8", ha="left", va="center",
            fontsize=7.3)
    ax.text(3.0, -1.95, "边上黑色数字为走廊通行时间；橙色区间为 A2 占用该走廊的时段",
            ha="center", va="center", fontsize=7, color="#333333")
    stem = os.path.join(HERE, "fig_example_net_v4_CN")
    fig.savefig(stem + ".pdf", bbox_inches="tight", pad_inches=0.04)
    fig.savefig(stem + ".png", dpi=200, bbox_inches="tight", pad_inches=0.04)
    print("wrote %s.pdf/.png" % stem)


if __name__ == "__main__":
    main()
