# -*- coding: utf-8 -*-
"""框架图（中文，v4）：在 fig_framework2_CN 基础上加一条灰色细线，
表示解码器输出的时间表与让行记录供局部搜索构造邻域。
fig_framework2_CN.* 供 v3 使用，保留不动。"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.patches as mpatches  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

from _style import use_cjk  # noqa: E402

use_cjk()
plt.rcParams["figure.dpi"] = 200

C_SCHED = "#08519c"
C_INNO1 = "#d95f02"
C_INNO2 = "#1b7f5e"
C_BOX = "#f7f7f7"
C_EDGE = "#5a5a5a"
C_INNER = "#ffffff"
F_INNO1 = "#fff3e8"
F_INNO2 = "#eaf6f1"


def box(ax, x, y, w, h, text, fc=C_INNER, ec=C_EDGE, lw=0.8, fs=8.2,
        weight="normal", style="round,pad=0.35", color="black", zorder=3,
        ha="center", ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, linewidth=lw,
                                linestyle=ls, facecolor=fc, edgecolor=ec,
                                zorder=zorder))
    if text:
        tx = x + w / 2 if ha == "center" else x + 1.2
        ax.text(tx, y + h / 2, text, ha=ha, va="center", fontsize=fs,
                fontweight=weight, color=color, zorder=zorder + 1,
                linespacing=1.4)


def arrow(ax, p, q, color=C_EDGE, lw=0.9, rad=0.0, ms=7, zorder=5):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=ms,
                                 linewidth=lw, color=color,
                                 connectionstyle="arc3,rad=%.2f" % rad,
                                 shrinkA=1.5, shrinkB=1.5, zorder=zorder))


def badge(ax, x, y, n, color, r=1.45):
    ax.add_patch(mpatches.Ellipse((x, y), 2 * r, 2 * r * 1.12,
                                  facecolor=color, edgecolor="white",
                                  linewidth=0.8, zorder=8))
    ax.text(x, y, str(n), ha="center", va="center", fontsize=6.8,
            color="white", fontweight="bold", zorder=9)


def vlabel(ax, x, y, s, fc=C_BOX, color=C_EDGE, fs=6.6):
    ax.text(x, y, "\n".join(s), linespacing=1.05, ha="center", va="center",
            fontsize=fs, color=color, zorder=6,
            bbox=dict(boxstyle="square,pad=0.15", fc=fc, ec="none"))


def main() -> None:
    fig, ax = plt.subplots(figsize=(13.2, 5.6))
    ax.set_xlim(-21, 126)
    ax.set_ylim(-5.6, 62)
    ax.axis("off")

    # ---------------- 输入 / 输出 ----------------
    box(ax, -19.5, 13, 15.5, 31,
        "输入：调度算例\n\n各工件的工序链\n各工序的可选机器\n及其加工时间\nAGV 数量\n路网与节点容量 $c$\n运行时间预算",
        fc=C_BOX, lw=1.0, fs=7.9, style="round,pad=0.3")
    arrow(ax, (-3.7, 28.5), (1.4, 28.5), lw=1.2, ms=9)

    box(ax, 109.5, 13, 15, 31,
        "输出\n\n无冲突时间表\n（工序起止时刻、\n各车任务与路径）\n及 $C_{\\max}$",
        fc=C_BOX, lw=1.0, fs=7.9, style="round,pad=0.3")

    # ---------------- 加工调度器 ----------------
    ax.add_patch(FancyBboxPatch((0.4, 3.4), 60.2, 55.6,
                                boxstyle="round,pad=0.2", linewidth=1.4,
                                facecolor="none", edgecolor=C_EDGE,
                                zorder=0.5))
    ax.text(30.5, 57.0, "加工调度器（机器指派与工序排序）",
            ha="center", va="center", fontsize=10, fontweight="bold")

    box(ax, 2, 5, 23.5, 46, "", fc=C_BOX, lw=1.0, style="round,pad=0.2",
        zorder=1)
    ax.text(13.75, 53.0, "文化基因算法", ha="center", va="center",
            fontsize=9.2, fontweight="bold")
    box(ax, 4.6, 38, 18.3, 7.5, "染色体种群\n（机器指派、工序排序；\n不含 AGV）", fs=7.6)
    box(ax, 4.6, 27.5, 18.3, 7.5, "交叉、变异\n局部搜索（改派、错峰）", fs=7.6)
    box(ax, 4.6, 17, 18.3, 7, "适应度 $=$ 可实现的 $C_{\\max}$", fs=7.8)
    box(ax, 4.6, 8, 18.3, 5.5, "选择", fs=7.8)
    arrow(ax, (13.75, 38), (13.75, 35.0))
    arrow(ax, (13.75, 17), (13.75, 13.5))
    arrow(ax, (3.4, 10.5), (3.4, 41.5))
    vlabel(ax, 3.4, 26.0, "下一代")

    box(ax, 30.5, 5, 28.5, 46, "", fc=C_BOX, lw=1.0, style="round,pad=0.2",
        zorder=1)
    ax.text(44.75, 53.0, "解码器（适应度评价）", ha="center", va="center",
            fontsize=9.2, fontweight="bold")
    box(ax, 33, 41, 24, 5.5, "按工序序列取下一道工序", fs=7.8)
    box(ax, 33, 31, 24, 7.5, "生成运输任务\n（取货点、目的地、就绪时刻）", fs=7.6)
    box(ax, 33, 19.5, 24, 8.5, "交给运输规划器\n得到承运 AGV 与送达时刻", fs=7.8)
    box(ax, 33, 8, 24, 8.5, "排定加工\n开工 $=\\max$(送达, 机器空闲)\n记录让行", fs=7.6)
    arrow(ax, (45, 41), (45, 38.5))
    arrow(ax, (45, 31), (45, 28.0))
    arrow(ax, (45, 19.5), (45, 16.5))
    arrow(ax, (31.9, 14.2), (31.9, 43.5))
    vlabel(ax, 31.9, 27.5, "下一道工序")

    # 候选解：文化基因算法 -> 解码器
    ax.plot([23.3, 28.2, 28.2], [31.2, 31.2, 44.0], color=C_EDGE, lw=1.1,
            zorder=5)
    arrow(ax, (28.2, 44.0), (32.7, 44.0), lw=1.1)
    vlabel(ax, 28.2, 38.0, "候选解", fc="white", fs=6.8)

    # 路径规划内嵌评价：解码结果 -> 适应度
    arrow(ax, (32.7, 9.4), (23.0, 19.0), color=C_EDGE, lw=1.4, rad=-0.18,
          ms=8)
    ax.text(27.6, 9.6, "$C_{\\max}$", ha="center", va="center", fontsize=7.6,
            color=C_EDGE)

    # 时间表与让行记录：解码器 -> 局部搜索
    arrow(ax, (32.7, 12.6), (23.2, 29.2), color=C_EDGE, lw=0.9, rad=-0.15,
          ms=7)
    ax.text(27.9, 21.0, "时间表\n让行记录", ha="center", va="center",
            fontsize=6.2, color=C_EDGE, linespacing=1.1, zorder=6,
            bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"))

    # ---------------- 运输规划器 ----------------
    ax.add_patch(FancyBboxPatch((66.4, 3.4), 38.4, 55.6,
                                boxstyle="round,pad=0.2", linewidth=1.4,
                                facecolor=C_BOX, edgecolor=C_EDGE,
                                zorder=0.5))
    ax.text(85.6, 57.0, "运输规划器（选车与无冲突路径）",
            ha="center", va="center", fontsize=10, fontweight="bold")

    # 创新点 1：选车
    box(ax, 68, 31, 35.2, 22.5, "", fc=F_INNO1, ec=C_INNO1, lw=1.6,
        style="round,pad=0.2", zorder=1.5)
    badge(ax, 70.6, 51.0, 1, C_INNO1)
    ax.text(72.9, 51.0, "选车：剪枝复用的逐车规划派遣", ha="left",
            va="center", fontsize=8.6, fontweight="bold", color=C_INNO1,
            zorder=6)
    box(ax, 69.6, 32.5, 32.0, 15.8,
        "· 按送达时刻下界 $\\mathrm{lb}$ 升序考察各候选 AGV\n"
        "· $\\mathrm{lb}$ 已不可能胜出 → 跳过（下界剪枝）\n"
        "· 否则为其规划路径，得实际送达时刻\n"
        "· 选送达最早者，重放其路径写入预约表\n"
        "   （胜者路径复用，不重新搜索）",
        fs=7.4, ha="left", zorder=3)

    # 创新点 2：路径规划
    box(ax, 68, 15, 35.2, 12.6, "", fc=F_INNO2, ec=C_INNO2, lw=1.6,
        style="round,pad=0.2", zorder=1.5)
    badge(ax, 70.6, 25.4, 2, C_INNO2)
    ax.text(72.9, 25.4, "路径规划：容量感知安全区间搜索",
            ha="left", va="center", fontsize=8.2, fontweight="bold",
            color=C_INNO2, zorder=6)
    box(ax, 69.6, 15.9, 32.0, 7.4,
        "· 节点安全区间按容量 $c$ 定义\n"
        "· 取货、送货两阶段标签；必要时驱离\n"
        "  停放车，送达后停放或驶离",
        fs=7.3, ha="left", zorder=3)

    box(ax, 68, 5, 35.2, 6.8,
        "预约表：走廊整段互锁\n节点容量：路口 1、机器 $c$、毛坯库与成品库不限",
        fs=7.4, zorder=3)

    # 选车 <-> 路径规划
    arrow(ax, (78.0, 31.0), (78.0, 27.9), lw=1.0)
    ax.text(77.2, 29.5, "为候选 AGV 规划", ha="right", va="center",
            fontsize=6.6, color=C_EDGE)
    arrow(ax, (90.0, 27.9), (90.0, 31.0), lw=1.0)
    ax.text(90.8, 29.5, "送达时刻", ha="left", va="center", fontsize=6.6,
            color=C_EDGE)
    # 路径规划 <-> 预约表
    arrow(ax, (78.0, 12.0), (78.0, 15.0), lw=1.0)
    ax.text(77.2, 13.5, "查询", ha="right", va="center", fontsize=6.6,
            color=C_EDGE)
    arrow(ax, (90.0, 15.0), (90.0, 12.0), lw=1.0)
    ax.text(90.8, 13.5, "试写占用，规划后恢复", ha="left", va="center", fontsize=6.6,
            color=C_EDGE)
    # 胜者路径写入预约表
    ax.plot([103.4, 104.3, 104.3], [36.0, 36.0, 8.4], color=C_INNO1, lw=1.0,
            zorder=5)
    arrow(ax, (104.3, 8.4), (103.4, 8.4), color=C_INNO1, ms=6)
    vlabel(ax, 104.3, 22.5, "写入胜者", fc=C_BOX, color=C_INNO1)

    # ---------------- 两个器之间的接口 ----------------
    arrow(ax, (57.2, 33.5), (67.8, 42.5), lw=1.3, rad=-0.12, ms=8)
    ax.text(62.6, 42.0, "运输任务", ha="center", va="center", fontsize=7.2,
            color=C_EDGE)
    arrow(ax, (67.8, 22.0), (57.4, 23.5), color=C_EDGE, lw=1.3, ms=8)
    ax.text(62.6, 18.6, "承运 AGV\n送达时刻", ha="center", va="center",
            fontsize=7.0, color=C_EDGE, linespacing=1.15)

    # 最好解 -> 输出
    ax.plot([45, 45, 117], [3.0, 1.2, 1.2], color=C_EDGE, lw=1.2,
            solid_capstyle="butt", zorder=5)
    arrow(ax, (117, 1.2), (117, 12.4), lw=1.2, ms=9)
    ax.text(111.0, -0.4, "运行时间用完：搜索所得最好解", ha="center",
            va="center", fontsize=7.4, color=C_EDGE)

    # ---------------- 图例 ----------------
    badge(ax, 3.5, -3.6, 1, C_INNO1)
    ax.text(6.8, -3.6, "创新点 1：剪枝复用的逐车规划派遣", ha="left",
            va="center", fontsize=7.8, color=C_INNO1, fontweight="bold")
    badge(ax, 41.5, -3.6, 2, C_INNO2)
    ax.text(44.8, -3.6, "创新点 2：容量感知安全区间搜索", ha="left",
            va="center", fontsize=7.8,
            color=C_INNO2, fontweight="bold")

    stem = os.path.join(HERE, "fig_framework2_v4_CN")
    fig.savefig(stem + ".pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(stem + ".png", dpi=200, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print("wrote", stem + ".pdf/.png")


if __name__ == "__main__":
    main()
