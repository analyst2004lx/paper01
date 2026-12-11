# -*- coding: utf-8 -*-
"""布局族 A 的四种路网（中文版），输出 fig_layouts_v3_CN（v3 专用）。

拓扑直接由 pdcs_new/tools/abc_matrix.build 生成，与主实验所用实例逐节点一致；
本脚本只负责给节点排坐标。机器一律经一条直支线接在走廊上的接入路口。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "..", "pdcs_new")))

from _style import FS_ANNOT, FS_LEG, FULL, plt, save, use_cjk  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from tools.abc_matrix import CASES, build  # noqa: E402

use_cjk()

C_STORE, C_MACH, C_JUNC = "#fdd49e", "#c6dbef", "white"
C_EDGE, C_ADD1, C_ADD2 = "#555555", "#d95f02", "#7570b3"
SPUR = 0.62


def layout(tag):
    case = next(c for c in CASES if c.get("tag") == tag)
    inst, _net, _c = build(case)
    edges = {frozenset((e["u"], e["v"])): e["time"] for e in inst.corridors}
    return inst, edges


def is_machine(n):
    return n.startswith("r")


def is_store(n):
    return n in ("v0", "w0")


def draw_node(ax, n, xy, label=None):
    x, y = xy
    if is_store(n):
        ax.add_patch(plt.Rectangle((x - 0.32, y - 0.24), 0.64, 0.48, fc=C_STORE,
                                   ec="black", lw=0.8, zorder=3))
        ax.text(x, y, label, ha="center", va="center", fontsize=FS_ANNOT, zorder=4)
    elif is_machine(n):
        ax.add_patch(plt.Rectangle((x - 0.2, y - 0.16), 0.4, 0.32, fc=C_MACH,
                                   ec="black", lw=0.7, zorder=3))
        ax.text(x, y, label, ha="center", va="center", fontsize=FS_ANNOT - 0.5,
                zorder=4)
    else:
        ax.plot([x], [y], "o", ms=4.2, mfc=C_JUNC, mec="black", mew=0.7, zorder=3)


def draw_edge(ax, a, b, color=C_EDGE, ls="-", lw=1.0, label=None, off=(0, 0.13)):
    ax.plot([a[0], b[0]], [a[1], b[1]], color=color, ls=ls, lw=lw, zorder=1)
    if label is not None:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], label,
                ha="center", va="center", fontsize=FS_ANNOT - 0.5, color="#333333")


def fmt(t):
    return f"{t:g}"


def machine_label(n):
    return f"M{n[1:]}"


# ---------------------------------------------------------------- 脊式
def spine_panel(ax):
    s11, e11 = layout("funnel")
    s21, e21 = layout("high")
    s22, e22 = layout("mid")
    near = sorted((n for n in s22.nodes if n.startswith("a")), key=lambda s: int(s[1:]))
    far = sorted((n for n in s22.nodes if n.startswith("b")), key=lambda s: int(s[1:]))
    dx, lane, gap = 0.75, 0.9, 2.2
    x0n = 2 * lane
    x0f = x0n + (len(near) - 1) * dx + gap
    pos = {"v0": (0.0, 0.0), "e1": (lane, 0.0), "e2": (lane, -0.9)}
    for k, n in enumerate(near):
        pos[n] = (x0n + k * dx, 0.0)
    for k, n in enumerate(far):
        pos[n] = (x0f + k * dx, 0.0)
    xm = (pos[near[-1]][0] + pos[far[0]][0]) / 2
    xr = pos[far[-1]][0]
    pos.update({"g1": (xm, 0.0), "g2": (xm, -0.9),
                "f1": (xr + lane, 0.0), "f2": (xr + lane, -0.9),
                "w0": (xr + 2 * lane, 0.0)})
    for pair in e22:
        a, b = tuple(pair)
        for leaf, other in ((a, b), (b, a)):
            if is_machine(leaf):
                pos[leaf] = (pos[other][0], SPUR + 0.16)
    assert set(pos) == set(s22.nodes), set(s22.nodes) ^ set(pos)

    labelled = set()
    for pair, t in e22.items():
        a, b = sorted(pair)
        if pair in e11:
            color, ls, lw = C_EDGE, "-", 1.1
        elif pair in e21:
            color, ls, lw = C_ADD1, "--", 1.1
        else:
            color, ls, lw = C_ADD2, ":", 1.4
        label, off = None, (0, -0.14)
        kind = ("spur" if any(is_machine(n) for n in pair)
                else "zone" if {a[0], b[0]} <= {"a", "b"}
                else "mid" if "g1" in pair else "lane" if pair in e11 else None)
        if kind and kind not in labelled and (kind != "spur" or near[0] in pair):
            labelled.add(kind)
            label = fmt(t)
            if kind == "spur":
                off = (-0.14, 0.0)
            elif kind == "mid":
                off = (0, 0.14)
        draw_edge(ax, pos[a], pos[b], color, ls, lw, label, off)

    names = {"v0": "$v_{\\mathrm{in}}$", "w0": "$v_{\\mathrm{out}}$"}
    for n in s22.nodes:
        draw_node(ax, n, pos[n], names.get(n, machine_label(n) if is_machine(n) else None))
    ax.text(0.0, -0.42, "毛坯库", ha="center", va="top", fontsize=FS_ANNOT)
    ax.text(pos["w0"][0], -0.42, "成品库", ha="center", va="top", fontsize=FS_ANNOT)
    ax.text(xm, 0.16, "中廊", ha="center", va="bottom", fontsize=FS_ANNOT)
    cx_n = (pos[near[0]][0] + pos[near[-1]][0]) / 2
    cx_f = (pos[far[0]][0] + pos[far[-1]][0]) / 2
    ax.text(cx_n, -0.6, "近端加工区", ha="center", va="center", fontsize=FS_ANNOT - 0.5)
    ax.text(cx_f, -0.6, "远端加工区", ha="center", va="center", fontsize=FS_ANNOT - 0.5)

    counts = "  ".join(f"{name} {len(i.nodes)}/{len(e)}" for name, i, e in
                       (("S11", s11, e11), ("S21", s21, e21), ("S22", s22, e22)))
    ax.text(pos["w0"][0] / 2, -1.45, "节点/走廊数：" + counts, ha="center", va="top",
            fontsize=FS_ANNOT)
    ax.set_title("(a) 脊式布局 S11、S21、S22", fontsize=8.5)
    ax.set_xlim(-0.6, pos["w0"][0] + 0.6)
    ax.set_ylim(-1.85, 1.4)


# ---------------------------------------------------------------- 网格
def grid_panel(ax, tag, title):
    inst, edges = layout(tag)
    rows = 1 + max(int(n[1:].split("_")[0]) for n in inst.nodes if n.startswith("n"))
    cols = 1 + max(int(n[1:].split("_")[1]) for n in inst.nodes if n.startswith("n"))
    pos = {}
    for n in inst.nodes:
        if n.startswith("n"):
            r, c = (int(v) for v in n[1:].split("_"))
            pos[n] = (c * 1.0, -r * 1.0)
    nbr = {}
    for pair in edges:
        a, b = tuple(pair)
        nbr.setdefault(a, []).append(b)
        nbr.setdefault(b, []).append(a)
    for n in inst.nodes:
        if n.startswith("m"):
            ends = [pos[v] for v in nbr[n] if v in pos]
            pos[n] = ((ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2)
    for leaf in inst.nodes:
        if leaf in pos:
            continue
        (j,) = nbr[leaf]
        x, y = pos[j]
        if leaf == "v0":
            pos[leaf] = (x - 0.5, y + 0.5)
        elif leaf == "w0":
            pos[leaf] = (x + 0.5, y - 0.5)
        elif y == round(y):
            up = -y < (rows - 1) / 2
            outside = y == 0.0 or -y == rows - 1
            d = SPUR if outside else SPUR - 0.2
            pos[leaf] = (x, y + (d if up else -d))
        else:
            left = x < (cols - 1) / 2
            pos[leaf] = (x + (-(SPUR - 0.2) if left else SPUR - 0.2), y)
    assert set(pos) == set(inst.nodes), set(inst.nodes) ^ set(pos)

    labelled = set()
    for pair, t in edges.items():
        a, b = sorted(pair)
        label, off = None, (0, 0.13)
        if "v0" in pair:
            kind, off = "store", (-0.14, -0.12)
        elif any(is_machine(n) for n in pair):
            kind, off = "spur", (-0.13, 0.0)
        elif any(n.startswith("m") for n in pair):
            kind = "half" if pos[a][1] == pos[b][1] == 0.0 else None
            off = (0, -0.14)
        else:
            kind = "grid" if pos[a][1] == pos[b][1] == 0.0 else None
        if kind == "half":
            label = fmt(t)
        elif kind and kind not in labelled and (kind != "spur" or
                                                pos[a][1] == 0.0 or pos[b][1] == 0.0):
            labelled.add(kind)
            label = fmt(t)
        draw_edge(ax, pos[a], pos[b], label=label, off=off)

    names = {"v0": "$v_{\\mathrm{in}}$", "w0": "$v_{\\mathrm{out}}$"}
    for n in inst.nodes:
        draw_node(ax, n, pos[n], names.get(n, machine_label(n) if is_machine(n) else None))
    ax.text(pos["v0"][0], pos["v0"][1] + 0.3, "毛坯库", ha="center", va="bottom",
            fontsize=FS_ANNOT)
    ax.text(pos["w0"][0], pos["w0"][1] - 0.3, "成品库", ha="center", va="top",
            fontsize=FS_ANNOT)
    ax.text((cols - 1) / 2, -rows - 0.25, f"节点/走廊数：{len(inst.nodes)}/{len(edges)}",
            ha="center", va="top", fontsize=FS_ANNOT)
    ax.set_title(title, fontsize=8.5)
    ax.set_xlim(-0.95, cols + 0.05)
    ax.set_ylim(-rows - 0.65, 1.2)


def main() -> None:
    fig = plt.figure(figsize=(FULL, 2.85))
    gs = fig.add_gridspec(1, 2, width_ratios=[11.5, 5.0], wspace=0.04)
    axes = [fig.add_subplot(gs[0, k]) for k in range(2)]
    spine_panel(axes[0])
    grid_panel(axes[1], "scatter", "(b) 网格布局 G")
    for ax in axes:
        ax.set_aspect("equal")
        ax.set_anchor("N")
        ax.axis("off")

    handles = [
        Line2D([], [], marker="o", ls="", ms=4.5, mfc=C_JUNC, mec="black",
               label="路口（容量 1）"),
        Line2D([], [], marker="s", ls="", ms=6, mfc=C_MACH, mec="black",
               label="机器节点（容量 $c$）"),
        Line2D([], [], marker="s", ls="", ms=7, mfc=C_STORE, mec="black",
               label="毛坯库、成品库（不限）"),
        Line2D([], [], color=C_EDGE, lw=1.1, label="走廊（数字为通行时间）"),
        Line2D([], [], color=C_ADD1, lw=1.1, ls="--", label="S21、S22 增加的两端通道"),
        Line2D([], [], color=C_ADD2, lw=1.4, ls=":", label="S22 另增的中段走廊"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=6, fontsize=FS_LEG - 0.5,
               frameon=False, bbox_to_anchor=(0.5, -0.02), handletextpad=0.4,
               columnspacing=1.0)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.90, bottom=0.12)
    save(fig, "fig_layouts_v3_CN")


if __name__ == "__main__":
    main()
