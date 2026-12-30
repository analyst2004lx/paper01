# -*- coding: utf-8 -*-
"""分层有界修复框架总图(中文)。原 fig_strc_framework_CN.* 保留。"""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fig_strc_framework_CN_new")

from _cjk_mpl import setup_cjk

setup_cjk()
plt.rcParams.update({"figure.dpi": 200})

C_MEAS = "#1f4e79"
C_REP = "#2d6a4f"
C_CTRL = "#c45c26"
C_A = "#6b4c7a"
C_OFF = "#6b6b6b"
C_BOX = "#f7f7f7"
C_EDGE = "#444444"


def box(ax, x, y, w, h, text, fc=C_BOX, ec=C_EDGE, fs=8.5, bold=False, tc="#111111", ls="-"):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.05",
        facecolor=fc, edgecolor=ec, linewidth=1.15, linestyle=ls, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight=("bold" if bold else "normal"),
            color=tc, zorder=3, linespacing=1.25)


def arrow(ax, x1, y1, x2, y2, color=C_EDGE, lw=1.2, ls="-"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="->", color=color, lw=lw, linestyle=ls),
                zorder=1)


def main() -> None:
    fig, ax = plt.subplots(figsize=(8.9, 5.55))
    ax.set_xlim(0, 16.6)
    ax.set_ylim(-0.2, 9.7)
    ax.axis("off")

    fs = 8.0
    # 输入与预先建好的部分
    box(ax, 0.05, 6.35, 1.7, 1.6, "初始排程 $\\mathcal{S}^0$\n+ 扰动 $\\mathcal{D}$",
        fc="#eef2f6", fs=8.5)
    box(ax, 2.75, 8.6, 5.6, 0.9, "扰动发生前预先建好：由 $\\mathcal{S}^0$ 建立预约依赖图 $G_R$",
        fc="#f2f2f2", ec=C_OFF, fs=fs, tc="#333333", ls="--")

    # 第一步:划界
    ax.add_patch(Rectangle((2.6, 5.75), 5.9, 2.6, facecolor="#e8eef5",
                           edgecolor=C_MEAS, lw=1.2, alpha=0.55, zorder=0))
    ax.text(5.55, 8.02, "第一步：划界", ha="center", fontsize=9,
            color=C_MEAS, fontweight="bold")
    box(ax, 2.75, 5.95, 2.55, 1.85,
        "起点占用 Src\n与扰动冲突的走廊占用，\n及受阻走廊两端的\n节点停留",
        fc="#dce6f1", ec=C_MEAS, fs=fs, tc=C_MEAS)
    box(ax, 5.6, 5.95, 2.75, 1.85,
        "预约影响集 Cl\n从起点沿依赖边\n可达的占用；所属运输\n构成改写集 $\\mathcal{W}$，\n其余运输冻结（$\\mathcal{F}$）",
        fc="#dce6f1", ec=C_MEAS, fs=fs, tc=C_MEAS)
    arrow(ax, 6.95, 8.6, 6.95, 7.8, C_OFF, ls="--")

    # 第二步:分层改写
    ax.add_patch(Rectangle((8.8, 5.75), 5.65, 2.6, facecolor="#e9f5ee",
                           edgecolor=C_REP, lw=1.2, alpha=0.55, zorder=0))
    ax.text(11.6, 8.02, "第二步：分层改写", ha="center", fontsize=9,
            color=C_REP, fontweight="bold")
    box(ax, 8.95, 5.95, 3.75, 1.85,
        "冻结的运输（$\\mathcal{F}$）：原样保留\n与扰动直接冲突的运输（$\\mathcal{Q}_0$）：\n在全图上重规划\n其余改写运输（平移集）：\n沿原路线只改时刻",
        fc="#d8efe3", ec=C_REP, fs=fs, tc=C_REP)
    box(ax, 12.95, 5.95, 1.35, 1.85, "无冲突\n校验",
        fc="#d8efe3", ec=C_REP, fs=8.5, tc=C_REP)
    box(ax, 14.85, 6.35, 1.65, 1.1, "修复后排程\n$\\mathcal{S}'$",
        fc="#eef2f6", fs=8.5)

    arrow(ax, 1.75, 7.15, 2.75, 7.15, C_MEAS)
    ax.text(2.17, 7.33, "B 类", fontsize=8.5, color=C_MEAS, ha="center", fontweight="bold")
    arrow(ax, 5.3, 6.88, 5.6, 6.88, C_MEAS)
    arrow(ax, 8.35, 6.88, 8.95, 6.88, C_REP)
    arrow(ax, 12.7, 6.88, 12.95, 6.88, C_REP)
    arrow(ax, 14.3, 6.9, 14.85, 6.9, C_REP)
    ax.text(14.57, 7.08, "通过", fontsize=7.5, color=C_REP, ha="center")

    # 第三步:失败后重试
    ax.add_patch(Rectangle((2.6, 2.5), 11.85, 2.6, facecolor="#fff8f0",
                           edgecolor=C_CTRL, lw=1.1, alpha=0.6, zorder=0))
    ax.text(8.5, 4.78, "第三步：失败后重试（每重试一级，都重新执行第二步）", ha="center", fontsize=9,
            color="#7a3b10", fontweight="bold")
    box(ax, 2.75, 2.7, 3.3, 1.7, "(1) 调整规划次序\n规划失败的运输提前规划，\n至多 3 次",
        fc="#fff4e8", ec=C_CTRL, fs=fs, tc="#7a3b10")
    box(ax, 6.45, 2.7, 3.3, 1.7, "(2) 改写集全图重规划\n$\\mathcal{W}$ 内全部运输\n都在全图上重规划",
        fc="#fff4e8", ec=C_CTRL, fs=fs, tc="#7a3b10")
    box(ax, 10.15, 2.7, 4.15, 1.7,
        "(3) 扩大改写集 $\\mathcal{W}$\n依次加入 $\\mathcal{W}$ 内运输所属工件\n此后的运输、承运 AGV 此后的\n运输、全部尚未完成的运输",
        fc="#fff4e8", ec=C_CTRL, fs=fs, tc="#7a3b10")
    arrow(ax, 6.05, 3.55, 6.45, 3.55, C_CTRL)
    arrow(ax, 9.75, 3.55, 10.15, 3.55, C_CTRL)
    arrow(ax, 13.62, 5.95, 13.62, 5.1, C_CTRL)
    ax.text(13.75, 5.45, "失败", fontsize=7.5, color=C_CTRL, va="center")
    arrow(ax, 10.8, 5.1, 10.8, 5.95, C_CTRL)
    ax.text(10.95, 5.45, "重新执行第二步", fontsize=7.5, color=C_CTRL, va="center")

    # A 类扰动:换车或改派后重新排定
    ax.add_patch(Rectangle((2.6, 0.0), 11.85, 2.1, facecolor="#f3eef7",
                           edgecolor=C_A, lw=1.2, alpha=0.6, zorder=0))
    ax.text(8.5, 1.77, "A 类扰动：换车或改派，再重新排定（不划界、不重试）", ha="center", fontsize=9,
            color=C_A, fontweight="bold")
    box(ax, 2.75, 0.2, 4.6, 1.3,
        "换车或改派\nAGV 故障：由其余 AGV 接替\n机器故障：改派到其余候选机器",
        fc="#e6dcee", ec=C_A, fs=fs, tc=C_A)
    box(ax, 7.75, 0.2, 4.8, 1.3,
        "固定前缀解码\n已开始的部分原样保留，\n其余按原加工顺序重新排定",
        fc="#e6dcee", ec=C_A, fs=fs, tc=C_A)
    box(ax, 12.95, 0.2, 1.35, 1.3, "无冲突\n校验", fc="#e6dcee", ec=C_A, fs=8.5, tc=C_A)
    ax.plot([0.9, 0.9], [6.35, 0.85], color=C_A, lw=1.2, zorder=1)
    arrow(ax, 0.9, 0.85, 2.75, 0.85, C_A)
    ax.text(1.05, 3.6, "A 类", fontsize=8.5, color=C_A, va="center", fontweight="bold")
    arrow(ax, 7.35, 0.85, 7.75, 0.85, C_A)
    arrow(ax, 12.55, 0.85, 12.95, 0.85, C_A)
    ax.plot([14.3, 15.67], [0.85, 0.85], color=C_A, lw=1.2, zorder=1)
    arrow(ax, 15.67, 0.85, 15.67, 6.35, C_A)
    ax.text(15.52, 3.6, "通过", fontsize=7.5, color=C_A, ha="right", va="center")

    fig.tight_layout()
    fig.savefig(OUT + ".png", dpi=200, bbox_inches="tight")
    fig.savefig(OUT + ".pdf", bbox_inches="tight")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
