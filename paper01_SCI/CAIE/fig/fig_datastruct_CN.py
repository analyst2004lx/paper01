# -*- coding: utf-8 -*-
"""染色体、预约表与时间表的结构示意（中文，配合第 4 章解码器一节）。

(b)(c) 的数据取自第 4 章逐车规划派遣示例（J1：M1->M2，就绪 8，c=2，A3 胜出）；
(a) 为两工件、各两道工序的编码示意。本图不含实验数据。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

from _style import use_cjk  # noqa: E402

use_cjk()
plt.rcParams["figure.dpi"] = 200

C_EDGE = "#5a5a5a"
C_A = {"A1": "#9ecae1", "A2": "#fdae6b", "A3": "#74c476"}
C_PRIOR = "#d9d9d9"
C_LOADED = "#31a354"
C_EMPTY = "#a1d99b"
C_WAIT = "#e6550d"
C_PARK = "#f0f0f0"
C_PROC = "#6baed6"
TMAX = 20
INF = TMAX + 1.2


def cell(ax, x, y, w, h, text, fc="white", fs=8, weight="normal"):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=C_EDGE, lw=0.7))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight=weight)


def panel_a(ax):
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_title("(a) 染色体（两工件、各两道工序的示意）", fontsize=9, loc="left")
    ops = ["$O_{1,1}$", "$O_{1,2}$", "$O_{2,1}$", "$O_{2,2}$"]
    mach = ["M1", "M2", "M2", "M1"]
    ax.text(0.1, 8.6, "机器指派向量（按固定顺序列出全部工序）", fontsize=8)
    for i, (o, m) in enumerate(zip(ops, mach)):
        cell(ax, 0.3 + 2.2 * i, 7.0, 2.2, 0.9, o, fc="#f7f7f7", fs=8)
        cell(ax, 0.3 + 2.2 * i, 6.1, 2.2, 0.9, m, fs=8.5, weight="bold")
    ax.text(0.1, 4.6, "工序序列（工件 $j$ 的第 $i$ 次出现即 $O_{j,i}$）", fontsize=8)
    seq = ["1", "2", "1", "2"]
    meaning = ["$O_{1,1}$", "$O_{2,1}$", "$O_{1,2}$", "$O_{2,2}$"]
    for i, (g, o) in enumerate(zip(seq, meaning)):
        cell(ax, 0.3 + 2.2 * i, 3.1, 2.2, 0.9, g, fs=8.5, weight="bold")
        ax.text(0.3 + 2.2 * i + 1.1, 2.55, o, ha="center", va="center", fontsize=7.5,
                color="#555555")
    ax.text(0.1, 1.0, "不含 AGV：承运车与路径\n在解码时由运输规划器决定", fontsize=7.5,
            color="#08519c")


def lane_bar(ax, y, t0, t1, label, fc, hatch=None, ls="-", fs=7):
    t1v = min(t1, INF)
    ax.add_patch(Rectangle((t0, y - 0.32), t1v - t0, 0.64, facecolor=fc,
                           edgecolor=C_EDGE, lw=0.6, hatch=hatch, linestyle=ls))
    if label:
        ax.text((t0 + t1v) / 2, y, label, ha="center", va="center", fontsize=fs)
    if t1 > TMAX:
        ax.text(t1v + 0.1, y, "→∞", ha="left", va="center", fontsize=6.5)


def setup_time_axis(ax, labels, title):
    n = len(labels)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlim(0, TMAX + 2.2)
    ax.set_yticks(range(n))
    ax.set_yticklabels(labels, fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xticks(range(0, TMAX + 1, 2))
    ax.tick_params(axis="x", labelsize=7)
    ax.grid(axis="x", color="#e5e5e5", lw=0.5)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.set_title(title, fontsize=9, loc="left")


def panel_b(ax):
    labels = ["走廊 $v_{\\mathrm{in}}$–J", "走廊 J–M1", "走廊 J–M2",
              "路口 J（1）", "M1（$c=2$）", "M2（$c=2$）"]
    setup_time_axis(ax, labels, "(b) 预约表（写入 A3 的路径之后）")
    lane_bar(ax, 0, 0, 2, "A3", C_A["A3"])
    lane_bar(ax, 0, 9, 11, "A2", C_A["A2"])
    lane_bar(ax, 1, 2, 4, "A3", C_A["A3"])
    lane_bar(ax, 1, 7, 9, "A2", C_A["A2"])
    lane_bar(ax, 1, 9, 11, "A3", C_A["A3"])
    lane_bar(ax, 2, 11, 15, "A3", C_A["A3"])
    for t, who in ((2, "A3"), (9, "A2"), (11, "A3")):
        ax.plot([t, t], [3 - 0.3, 3 + 0.3], color=C_A[who], lw=2.2)
        ax.text(t, 3 - 0.42, who, ha="center", va="bottom", fontsize=6)
    ax.text(14.0, 3, "途经路口时瞬时通过", fontsize=6.5, va="center", color="#555555")
    ax.add_patch(Rectangle((0, 4 - 0.40), 7, 0.38, facecolor=C_PRIOR,
                           edgecolor=C_EDGE, lw=0.6, hatch="///"))
    ax.text(3.5, 4 - 0.21, "A2（先前任务）", ha="center", va="center", fontsize=6.5)
    ax.add_patch(Rectangle((4, 4 + 0.02), 5, 0.38, facecolor=C_A["A3"],
                           edgecolor=C_EDGE, lw=0.6))
    ax.text(6.5, 4 + 0.21, "A3", ha="center", va="center", fontsize=6.5)
    for t0, t1 in ((0, 4), (7, INF)):
        ax.add_patch(Rectangle((t0, 4 - 0.47), t1 - t0, 0.94, fill=False,
                               edgecolor="#08519c", lw=1.0, ls="--"))
    ax.text(15.2, 4, "虚线框：M1 相对 A1\n的安全区间", fontsize=6.2, color="#08519c",
            ha="center", va="center")
    ax.add_patch(Rectangle((4, 4 - 0.47), 3, 0.94, facecolor="#de2d26", alpha=0.12,
                           edgecolor="none"))
    lane_bar(ax, 5, 15, 99, "A3 停放", C_A["A3"])
    ax.set_xlabel("时刻", fontsize=7.5)


def panel_c(ax):
    labels = ["机器 M1", "机器 M2", "AGV A1", "AGV A2", "AGV A3"]
    setup_time_axis(ax, labels, "(c) 时间表：工序加工与各 AGV 的路径分段")
    lane_bar(ax, 0, 4, 8, "$O_{1,1}$", C_PROC)
    lane_bar(ax, 1, 15, 20, "$O_{1,2}$（$p=5$，示意）", C_PROC)
    lane_bar(ax, 2, 0, 4, "先前任务", C_PRIOR, hatch="///")
    lane_bar(ax, 2, 4, 99, "停放 $v_{\\mathrm{in}}$（未被选中）", C_PARK)
    lane_bar(ax, 3, 0, 7, "先前任务（停于 M1）", C_PRIOR, hatch="///")
    lane_bar(ax, 3, 7, 11, "空载 M1→J→$v_{\\mathrm{in}}$", C_EMPTY, fs=6.5)
    lane_bar(ax, 3, 11, 99, "停放 $v_{\\mathrm{in}}$", C_PARK)
    lane_bar(ax, 4, 0, 4, "满载 J1", C_LOADED)
    lane_bar(ax, 4, 4, 8, "待命 M1", C_PARK)
    lane_bar(ax, 4, 8, 9, "", C_WAIT)
    lane_bar(ax, 4, 9, 15, "满载 J1：M1→J→M2", C_LOADED, fs=6.5)
    lane_bar(ax, 4, 15, 99, "停放 M2", C_PARK)
    ax.annotate("让行等待 → 让行记录（J–M1，[8, 9)，A2 的行程）", xy=(8.5, 4 - 0.32),
                xytext=(4.6, 1.0), fontsize=6.5, color=C_WAIT, ha="left",
                arrowprops=dict(arrowstyle="->", color=C_WAIT, lw=0.7))
    chain = [(1, 15, 20), (4, 9, 15), (4, 8, 9), (0, 4, 8), (4, 0, 4)]
    for y, t0, t1 in chain:
        ax.add_patch(Rectangle((t0, y - 0.36), t1 - t0, 0.72, fill=False,
                               edgecolor="black", lw=1.8, zorder=5))
    ax.text(0, -0.42, "关键链（粗框）：$O_{1,2}$ 加工 ← A3 送料 ← 让行等待 ← $O_{1,1}$ 加工 ← A3 送料",
            fontsize=6.5, va="top", color="#333333", transform=ax.transAxes)
    ax.text(0, -0.30, "A3 路径：节点及到达/离开时刻 $v_{\\mathrm{in}}$ 0 → J 2 → M1 4（装货 8，"
            "9 离开）→ J 11 → M2 15。运输任务 $\\lambda_{1,2}$=(M1, M2, $r=8$)：A3 承运，"
            "装货 8，送达 15", fontsize=6.5, va="top", color="#333333",
            transform=ax.transAxes)
    ax.set_xlabel("时刻", fontsize=7.5)


def main() -> None:
    fig = plt.figure(figsize=(7.4, 5.6))
    gs = fig.add_gridspec(2, 2, width_ratios=[0.82, 1.18], height_ratios=[1.0, 0.95],
                          hspace=0.5, wspace=0.32)
    panel_a(fig.add_subplot(gs[0, 0]))
    panel_b(fig.add_subplot(gs[0, 1]))
    panel_c(fig.add_subplot(gs[1, :]))
    stem = os.path.join(HERE, "fig_datastruct_CN")
    fig.savefig(stem + ".pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(stem + ".png", dpi=200, bbox_inches="tight", pad_inches=0.05)
    print("wrote %s.pdf/.png" % stem)


if __name__ == "__main__":
    main()
