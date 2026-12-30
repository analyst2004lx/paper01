# -*- coding: utf-8 -*-
"""动机图(v4,单幅):同一排程的机器层与走廊层画在同一时间轴上。

机器层上各工序都判定可按原计划执行,走廊层上 k1 的占用却已与阻断冲突,
排在其后的 k2 须等 k1 驶离。旧版 fig_strc_motivate_CN 的下半幅(按影响集划界)
与 fig_strc_graphs_CN、fig_strc_closure_CN 重复,此版删去。
"""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

from _cjk_mpl import setup_cjk  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fig_strc_motivate_CN_04")

setup_cjk()

T_NOW, BLOCK = 5.0, (7.0, 9.0)
Y = {"M1": 8.7, "M2": 7.7, "e*": 5.0, "e2": 3.8, "e3": 2.8}
H, SEP, AXIS_Y = 0.64, 6.75, 2.1

OPS = [("M1", 0, 4, r"$O_{1,1}$"), ("M1", 4, 7, r"$O_{2,1}$"),
       ("M2", 12, 16, r"$O_{1,2}$"), ("M2", 16, 19, r"$O_{2,2}$")]
OCC = [("e*", 6, 9, r"$k_1$", "hit"), ("e2", 9, 12, r"$k_1$", "plan"),
       ("e*", 9, 12, r"$k_2$", "plan"), ("e2", 13, 16, r"$k_2$", "plan"),
       ("e3", 2, 4, r"$k_3$", "done"), ("e3", 13, 15.5, r"$k_3$", "plan")]
DELIVERS = [("e2", 12), ("e2", 16)]

C_OP, C_HIT, C_PLAN, C_DONE = "#e8eef5", "#c45c26", "#4f7396", "#d9d9d9"
C_RED, C_GREEN = "#8b1e1e", "#2e7d32"


def bar(ax, s, e, y, fc, text, tc="white", hatch=None):
    ax.add_patch(FancyBboxPatch(
        (s + 0.05, y - H / 2), e - s - 0.1, H,
        boxstyle="round,pad=0.0,rounding_size=0.12",
        facecolor=fc, edgecolor="#333333", linewidth=0.8, hatch=hatch, zorder=2))
    ax.text((s + e) / 2, y, text, ha="center", va="center", fontsize=8, color=tc, zorder=5)


def main() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    ax.set_xlim(-4.0, 25.2)
    ax.set_ylim(1.6, 10.1)
    ax.axis("off")

    ax.text(-3.7, (Y["M1"] + Y["M2"]) / 2, "机器层", fontsize=8, rotation=90,
            va="center", ha="center")
    ax.text(-3.7, Y["e2"], "走廊层", fontsize=8, rotation=90, va="center", ha="center")
    for key, name in (("M1", "机器 M1"), ("M2", "机器 M2"), ("e*", r"走廊 $e^\star$"),
                      ("e2", r"走廊 $e_2$"), ("e3", r"走廊 $e_3$")):
        ax.text(-0.4, Y[key], name, fontsize=7.5, ha="right", va="center")

    ax.plot([-0.2, 19.6], [SEP, SEP], color="#bbbbbb", lw=0.6)
    ax.annotate("", xy=(19.8, AXIS_Y), xytext=(-0.2, AXIS_Y),
                arrowprops=dict(arrowstyle="->", color="#444444", lw=0.8))
    ax.text(20.0, AXIS_Y, r"$t$", fontsize=8, va="center")
    ax.plot([T_NOW, T_NOW], [AXIS_Y, 9.45], color="#555555", lw=0.9, ls=(0, (4, 2)), zorder=1)
    ax.text(T_NOW, 9.5, r"$t_{\mathrm{now}}$", fontsize=8, ha="center", va="bottom")

    # 运输送达 -> 工序开工
    for row, e in DELIVERS:
        ax.plot([e, e], [Y[row] + H / 2, Y["M2"] - H / 2], color="#888888", lw=0.7,
                ls=":", zorder=1)

    for row, s, e, lab in OPS:
        bar(ax, s, e, Y[row], C_OP, lab, tc="#1a1a1a")
        ax.text(e - 0.15, Y[row] + H / 2 + 0.02, "√", fontsize=8.5, color=C_GREEN,
                ha="right", va="bottom", fontweight="bold")

    for row, s, e, lab, role in OCC:
        if role == "done":
            bar(ax, s, e, Y[row], C_DONE, lab, tc="#444444")
        elif role == "hit":
            bar(ax, s, e, Y[row], C_HIT, "")
            ax.text(s + 0.55, Y[row], lab, fontsize=8, color="white", ha="center",
                    va="center", zorder=5)
        else:
            bar(ax, s, e, Y[row], C_PLAN, lab)
    ax.text(3, Y["e3"] + H / 2 + 0.06, "已完成", fontsize=6.8, color="#555555",
            ha="center", va="bottom")

    # 阻断时段
    ax.add_patch(Rectangle((BLOCK[0], Y["e*"] - 0.46), BLOCK[1] - BLOCK[0], 0.92,
                           facecolor="none", edgecolor=C_RED, hatch="////",
                           linewidth=1.1, zorder=3))
    ax.text(sum(BLOCK) / 2, Y["e*"] - 0.52, "阻断时段", fontsize=7, color=C_RED,
            ha="center", va="top")
    ax.text(7.3, Y["e*"] + 1.12, r"$k_1$ 的占用与阻断冲突", fontsize=7.2, color=C_RED,
            ha="center", va="center")

    # 让行:k1 -> k2
    ax.add_patch(FancyArrowPatch(
        (8.2, Y["e*"] + 0.5), (10.5, Y["e*"] + H / 2), connectionstyle="arc3,rad=-0.45",
        arrowstyle="-|>", mutation_scale=9, color=C_HIT, lw=1.3, zorder=6))
    ax.text(12.3, Y["e*"], "$k_2$ 须等 $k_1$ 驶离，\n随之推迟", fontsize=7.2, color=C_HIT,
            ha="left", va="center", linespacing=1.35)

    # 右侧:两层各自的结论
    ax.text(20.0, (Y["M1"] + Y["M2"]) / 2, "AOR 只检查机器层：\n判定各工序均可执行，\n重调度范围为空",
            fontsize=7.5, color=C_GREEN, ha="left", va="center", linespacing=1.4)
    ax.text(20.0, (Y["e*"] + Y["e2"]) / 2, "走廊层：\n占用已与阻断冲突，\n原排程不可行",
            fontsize=7.5, color=C_RED, ha="left", va="center", linespacing=1.4)

    fig.subplots_adjust(0, 0, 1, 1)
    fig.savefig(OUT + ".png", dpi=200, bbox_inches="tight")
    fig.savefig(OUT + ".pdf", bbox_inches="tight")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
