# -*- coding: utf-8 -*-
"""实验所用路网（中文版，毛坯库与成品库分设，paper04 v4 用），输出 fig_strc_layouts_CN_04。

拓扑逐条读自 STRC_v4/input/instances 下实验实际加载的算例文件；本脚本只负责给节点排坐标，
不手工增删走廊。上排为枢纽式布局，挂在同一枢纽上的机器画在主干上下两侧；
下排为网格，机器经一条垂直于走廊的支线接在走廊中点的接入路口上，两库经水平支线接在角点路口外侧。
"""
from __future__ import annotations

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from _cjk_mpl import setup_cjk  # noqa: E402

setup_cjk()

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
INST = os.path.join(ROOT, "STRC_v4", "input", "instances")
OUT = os.path.join(HERE, "fig_strc_layouts_CN_04")

C_IN, C_OUT, C_MACH, C_JUNC = "#fdd49e", "#c7e9c0", "#c6dbef", "white"
C_EDGE, C_ADD1, C_ADD2, C_GONE = "#555555", "#d95f02", "#7570b3", "#c0c0c0"
FS = 7.0


def load(rel):
    with open(os.path.join(INST, rel), encoding="utf-8") as fh:
        d = json.load(fh)
    net = d["network"]
    edges = {frozenset((c["u"], c["v"])): c["time"] for c in net["corridors"]}
    machines = {m["node"]: m["id"] for m in d["machines"]}
    return net["lu_node"], net["out_node"], net["nodes"], edges, machines, d.get("_spec", {})


def fmt(t):
    return f"{t:g}"


def draw_node(ax, n, xy, vin, vout, machines, store_wh=(0.50, 0.34), mach_wh=(0.40, 0.30)):
    x, y = xy
    if n in (vin, vout):
        w, h = store_wh
        ax.add_patch(plt.Rectangle((x - w / 2, y - h / 2), w, h,
                                   fc=C_IN if n == vin else C_OUT,
                                   ec="black", lw=0.8, zorder=3))
        tag = r"$v_{\mathrm{in}}$" if n == vin else r"$v_{\mathrm{out}}$"
        ax.text(x, y, tag, ha="center", va="center", fontsize=FS - 0.5, zorder=4)
    elif n in machines:
        w, h = mach_wh
        ax.add_patch(plt.Rectangle((x - w / 2, y - h / 2), w, h, fc=C_MACH,
                                   ec="black", lw=0.7, zorder=3))
        ax.text(x, y, f"M{machines[n]}", ha="center", va="center",
                fontsize=FS - 1.0, zorder=4)
    else:
        ax.plot([x], [y], "o", ms=3.6, mfc=C_JUNC, mec="black", mew=0.7, zorder=3)


def draw_edge(ax, a, b, color=C_EDGE, ls="-", lw=1.0, label=None, off=(0, 0.13)):
    ax.plot([a[0], b[0]], [a[1], b[1]], color=color, ls=ls, lw=lw, zorder=1)
    if label is not None:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], label,
                ha="center", va="center", fontsize=FS - 0.5, color="#333333")


def finish(ax, title, footer, fy):
    ax.set_title(title, fontsize=8)
    ax.text(0.5, fy, footer, transform=ax.transAxes, ha="center", va="top",
            fontsize=FS - 0.5)
    ax.set_aspect("equal")
    ax.set_anchor("N")
    ax.axis("off")


def hand_panel(ax, rel, title, pos, offs):
    vin, vout, nodes, edges, machines, _ = load(rel)
    assert set(pos) == set(nodes), set(nodes) ^ set(pos)
    for pair, t in edges.items():
        a, b = sorted(pair)
        draw_edge(ax, pos[a], pos[b], label=fmt(t), off=offs.get(pair, (0, 0.14)))
    for n in nodes:
        draw_node(ax, n, pos[n], vin, vout, machines)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ax.set_xlim(min(xs) - 0.45, max(xs) + 0.45)
    ax.set_ylim(min(ys) - 0.3, max(ys) + 0.3)
    finish(ax, title, f"节点/走廊数：{len(nodes)}/{len(edges)}", -0.02)


def hub_panel(ax):
    tags = {"S11": "LD11", "S21": "LD21", "S22": "LD22"}
    nets = {k: load(os.path.join("ext", f"S8x4x4-{v}-H0.3-F0.6-A4-s42.json"))
            for k, v in tags.items()}
    vin, vout, nodes, e22, machines, _ = nets["S22"]
    e11, e21 = nets["S11"][3], nets["S21"][3]
    pos = {"v0": (0.0, 0.0), "e1": (0.9, 0.0), "e2": (0.9, -1.25), "h1": (1.8, 0.0),
           "g1": (3.3, 0.0), "g2": (3.3, -1.25), "h2": (4.8, 0.0),
           "f1": (5.7, 0.0), "f2": (5.7, -1.25), "w0": (6.6, 0.0),
           "r1": (1.8, 0.95), "r2": (1.8, -0.95), "r3": (4.8, 0.95), "r4": (4.8, -0.95)}
    assert set(pos) == set(nodes), set(nodes) ^ set(pos)
    labelled_spur = False
    for pair, t in e22.items():
        a, b = sorted(pair)
        if pair in e11:
            color, ls, lw = C_EDGE, "-", 1.1
        elif pair in e21:
            color, ls, lw = C_ADD1, "--", 1.1
        else:
            color, ls, lw = C_ADD2, ":", 1.4
        label, off = None, (0, -0.15)
        if pair in e11:
            if not any(n in machines for n in pair):
                label = fmt(t)
            elif not labelled_spur and "r1" in pair:
                labelled_spur, label, off = True, fmt(t), (-0.14, 0.0)
        draw_edge(ax, pos[a], pos[b], color, ls, lw, label, off)
    for n in nodes:
        draw_node(ax, n, pos[n], vin, vout, machines)
    ax.text(3.3, 0.1, "中廊", ha="center", va="bottom", fontsize=FS)
    for x in (1.8, 4.8):
        ax.text(x + 0.1, 0.08, "枢纽", ha="left", va="bottom", fontsize=FS - 0.5)
    counts = "  ".join(f"{k} {len(v[2])}/{len(v[3])}" for k, v in nets.items())
    ax.set_xlim(-0.45, 7.05)
    ax.set_ylim(-1.45, 1.25)
    finish(ax, "(c) 脊式布局 S11、S21、S22", "节点/走廊数：" + counts, -0.02)


MACH_W, MACH_H, SPUR_D = 0.44, 0.28, 0.42


def _grid_xy(n, cols):
    if n.startswith("g"):
        k = int(n[1:]) - 1
        return float(k % cols), -float(k // cols)
    r, c = n[1:].split("_")
    return float(c), -float(r)


def _is_grid(n):
    return (n.startswith("g") and n[1:].isdigit()) or (n.startswith("n") and "_" in n)


def grid_panel(ax, rel, title):
    vin, vout, nodes, edges, machines, spec = load(os.path.join("pub", rel))
    rows, cols = spec["grid_rows"], spec["grid_cols"]
    nbrs = {n: [] for n in nodes}
    for pair in edges:
        a, b = tuple(pair)
        nbrs[a].append(b)
        nbrs[b].append(a)
    pos = {n: _grid_xy(n, cols) for n in nodes if _is_grid(n)}
    for n in nodes:
        if n not in pos and n not in machines and n not in (vin, vout):
            a, b = [m for m in nbrs[n] if m in pos]
            pos[n] = ((pos[a][0] + pos[b][0]) / 2, (pos[a][1] + pos[b][1]) / 2)
    for s, dx in ((vin, -0.62), (vout, 0.62)):
        (corner,) = nbrs[s]
        pos[s] = (pos[corner][0] + dx, pos[corner][1])

    # 每台机器可放在其走廊两侧之一:穷举各机器的朝向,取机器框互压最少、同格机器最少、
    # 网格外缘朝外最多的组合
    ms = sorted(machines, key=lambda n: machines[n])
    opts = []
    for m in ms:
        (acc,) = nbrs[m]
        ax_, ay_ = pos[acc]
        if abs(ay_ - round(ay_)) < 1e-9:
            sides, rim = [(0, 1), (0, -1)], ay_ in (0.0, -(rows - 1.0))
        else:
            sides, rim = [(1, 0), (-1, 0)], ax_ in (0.0, cols - 1.0)
        row = []
        for sx, sy in sides:
            cx, cy = ax_ + sx * SPUR_D, ay_ + sy * SPUR_D
            inside = 0 <= cx <= cols - 1 and -(rows - 1) <= cy <= 0
            row.append(((cx, cy), rim and inside))
        opts.append(row)
    best = None
    for code in range(2 ** len(ms)):
        pick = [opts[i][(code >> i) & 1] for i in range(len(ms))]
        pts = [p for p, _ in pick]
        clash = sum(abs(a[0] - b[0]) < MACH_W + 0.06 and abs(a[1] - b[1]) < MACH_H + 0.06
                    for i, a in enumerate(pts) for b in pts[i + 1:])
        cells = [(int(x // 1), int(y // 1)) for x, y in pts]
        share = len(cells) - len(set(cells))
        key = (clash, share, sum(inw for _, inw in pick), code)
        if best is None or key < best[0]:
            best = (key, pts)
    for m, p in zip(ms, best[1]):
        pos[m] = p
    assert set(pos) == set(nodes), set(nodes) ^ set(pos)

    for a, b in spec.get("grid_removed_edges", []):
        pa, pb = pos[f"g{a}"], pos[f"g{b}"]
        draw_edge(ax, pa, pb, color=C_GONE, ls=(0, (1.5, 1.5)), lw=0.9)
    shown = False
    for pair, t in sorted(edges.items(), key=lambda kv: sorted(kv[0])):
        a, b = sorted(pair)
        label = None
        if not shown and _is_grid(a) and _is_grid(b) and pos[a][1] == pos[b][1] == 0.0:
            label, shown = fmt(t), True
        draw_edge(ax, pos[a], pos[b], label=label, off=(0, 0.16))
    for n in nodes:
        draw_node(ax, n, pos[n], vin, vout, machines,
                  store_wh=(0.60, 0.36), mach_wh=(MACH_W, MACH_H))
    ax.set_xlim(-1.0, cols - 1 + 1.0)
    ax.set_ylim(-(rows - 1) - 0.6, 0.6)
    finish(ax, title, f"节点/走廊数：{len(nodes)}/{len(edges)}", -0.02)


def main() -> None:
    fig = plt.figure(figsize=(7.2, 4.3))
    top = fig.add_gridspec(1, 3, width_ratios=[5.2, 6.2, 7.9], left=0.005,
                           right=0.995, top=0.95, bottom=0.60, wspace=0.08)
    bot = fig.add_gridspec(1, 4, width_ratios=[5, 5, 5, 6], left=0.01,
                           right=0.99, top=0.55, bottom=0.11, wspace=0.10)

    hand_panel(fig.add_subplot(top[0, 0]), "example_3x3x2.json", "(a) 小例",
               {"v0": (0.0, 0.0), "c1": (1.2, 0.0), "r1": (1.2, 0.95),
                "c2": (2.9, 0.0), "r2": (2.9, 0.95), "r3": (2.9, -0.95), "w0": (4.1, 0.0)},
               {frozenset(("c1", "r1")): (-0.14, 0.0),
                frozenset(("c2", "r2")): (-0.14, 0.0),
                frozenset(("c2", "r3")): (-0.14, 0.0)})
    hand_panel(fig.add_subplot(top[0, 1]), "congested_8x4x4.json", "(b) 拥堵例",
               {"v0": (0.0, 0.0), "c1": (1.2, 0.0), "r1": (1.2, 0.95),
                "r2": (1.2, -0.95), "c2": (3.9, 0.0), "r3": (3.9, 0.95),
                "r4": (3.9, -0.95), "w0": (5.1, 0.0)},
               {frozenset(("c1", "r1")): (-0.14, 0.0),
                frozenset(("c1", "r2")): (-0.14, 0.0),
                frozenset(("c2", "r3")): (-0.14, 0.0),
                frozenset(("c2", "r4")): (-0.14, 0.0)})
    hub_panel(fig.add_subplot(top[0, 2]))

    # 按网格边长、机器台数、布置方式(分散在前)排序;G 为机器分散布置的网格,C 为机器成组布置的网格
    grids = (("S8x5x4-LyuL3E-H0.3-F0.6-A4-s42.json", "(d) G4M5"),
             ("S8x8x4-LC21-H0.3-F0.6-A4-s42.json", "(e) G4M8"),
             ("S8x8x4-LCU21-H0.3-F0.6-A4-s42.json", "(f) C4M8"),
             ("S8x8x4-LyuL6E-H0.3-F0.6-A4-s42.json", "(g) G5M8"))
    for k, (rel, title) in enumerate(grids):
        grid_panel(fig.add_subplot(bot[0, k]), rel, title)

    handles = [
        Line2D([], [], marker="s", ls="", ms=7, mfc=C_IN, mec="black", label="毛坯库"),
        Line2D([], [], marker="s", ls="", ms=7, mfc=C_OUT, mec="black", label="成品库"),
        Line2D([], [], marker="s", ls="", ms=6, mfc=C_MACH, mec="black",
               label="机器节点"),
        Line2D([], [], marker="o", ls="", ms=4.5, mfc=C_JUNC, mec="black",
               label="路口"),
        Line2D([], [], color=C_EDGE, lw=1.1, label="走廊（数字为通行时间）"),
        Line2D([], [], color=C_ADD1, lw=1.1, ls="--", label="S21、S22 增加的进出通道"),
        Line2D([], [], color=C_ADD2, lw=1.4, ls=":", label="S22 另增的中段走廊"),
        Line2D([], [], color=C_GONE, lw=0.9, ls=(0, (1.5, 1.5)),
               label="原网格中缺失的走廊"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=FS - 0.5,
               frameon=False, bbox_to_anchor=(0.5, -0.01), handletextpad=0.4,
               columnspacing=1.0)
    fig.savefig(OUT + ".pdf")
    fig.savefig(OUT + ".png", dpi=200)
    print("wrote", OUT + ".pdf")


if __name__ == "__main__":
    main()
