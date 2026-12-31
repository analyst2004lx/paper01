"""案例甘特图中文版：example_3x3x2 / seed 42，走廊阻断下的原排程与分层改写后的排程。

每幅图上部为各机器上的工序，下部为被阻断走廊上的占用。
"""
from __future__ import annotations

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fig_strc_case_CN_04")
STRC = os.path.abspath(os.path.join(HERE, "..", "..", "STRC_v4"))
for p in (HERE, STRC):
    if p not in sys.path:
        sys.path.insert(0, p)

from _cjk_mpl import setup_cjk  # noqa: E402

setup_cjk()

RED, BLUE, GREY, OP, BLOCK = "#b03a2e", "#2f6296", "#c4c9ce", "#e8eef5", "#f6dcd9"
EDGE = "#222222"
Y_COR = -0.2


def _draw_panel(ax, result, reservations, *, t_now, block, title) -> int:
    """画一幅图，返回与阻断时段重叠的占用数。"""
    cid, t0, t1 = block
    ops = [r for r in result.ops.values() if not r.pseudo and r.machine is not None]
    machines = sorted({r.machine for r in ops})
    ymap = {m: i + 1 for i, m in enumerate(machines)}
    for r in ops:
        w = r.finish - r.start
        ax.barh(ymap[r.machine], w, left=r.start, height=0.55,
                color=OP, edgecolor=EDGE, linewidth=0.7, zorder=3)
        ax.text(r.start + w / 2, ymap[r.machine], f"$O_{{{r.job},{r.i}}}$",
                ha="center", va="center", fontsize=7, zorder=4)

    hits = 0
    for r in reservations:
        if r.corridor != cid:
            continue
        hit = r.t_start < t1 and r.t_end > t0
        hits += hit
        color = RED if hit else (GREY if r.t_start < t_now else BLUE)
        ax.barh(Y_COR, r.t_end - r.t_start, left=r.t_start, height=0.55,
                color=color, edgecolor=EDGE, linewidth=0.7, zorder=3)
        ax.text((r.t_start + r.t_end) / 2, Y_COR, f"$k_{r.agv}$",
                ha="center", va="center", fontsize=7,
                color=EDGE if color == GREY else "white", zorder=4)
    ax.barh(Y_COR, t1 - t0, left=t0, height=0.95, facecolor=BLOCK,
            edgecolor=RED, hatch="////", linewidth=0.8, zorder=1)

    top = len(machines)
    ax.axhline(0.45, color="#999999", lw=0.7)
    ax.axvline(t_now, color="#444444", ls="--", lw=1.0, zorder=2)
    ax.text(t_now - 0.4, top + 0.45, r"$t_{\mathrm{now}}$",
            ha="right", va="bottom", fontsize=8)
    ax.set_yticks([ymap[m] for m in machines] + [Y_COR])
    ax.set_yticklabels([f"机器 M{m}" for m in machines] + ["被阻断走廊"], fontsize=8)
    ax.set_ylim(-0.95, top + 1.0)
    ax.set_title(title, fontsize=9, loc="left")
    ax.tick_params(axis="x", labelsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return hits


def main() -> None:
    from algorithm.clbs_bridge import CLBS_INPUT, Network, load_instance
    from algorithm.disturbance import Disturbance
    from algorithm.repair import repair_with_strc
    from algorithm.schedule_io import (
        build_baseline,
        pick_busy_corridor,
        reservations_from_result,
    )

    inst = load_instance(os.path.join(CLBS_INPUT, "example_3x3x2.json"))
    net = Network(inst.nodes, inst.corridors, inst.lu_node)
    bundle = build_baseline(inst, net, seed=42, mode="heuristic")
    t_now = 0.35 * bundle.makespan
    cid, t0, t1, _ = pick_busy_corridor(bundle.reservations, t_now=t_now)
    dist = Disturbance(type="corridor_block", t_now=t_now, corridor=cid,
                       t_start=t0, t_end=t1)
    rep = repair_with_strc(inst, net, bundle, dist, expand_on_fail=False)
    assert rep.feasible and rep.result is not None, rep.errors[:3]

    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)
    block = (cid, t0, t1)
    before = _draw_panel(axes[0], bundle.result, bundle.reservations,
                         t_now=t_now, block=block, title="(a) 原排程：阻断后不可行")
    after = _draw_panel(axes[1], rep.result, reservations_from_result(rep.result),
                        t_now=t_now, block=block, title="(b) 分层改写后：可行")
    assert before > 0 and after == 0, (before, after)

    axes[0].text(t1 + 1, Y_COR, f"{before} 条占用与阻断冲突",
                 fontsize=8, color=RED, va="center")
    axes[1].set_xlim(0, 68)
    axes[1].set_xlabel("时间", fontsize=8)
    fig.legend(handles=[
        Patch(facecolor=OP, edgecolor=EDGE, label="工序加工"),
        Patch(facecolor=GREY, edgecolor=EDGE, label="已开始的占用（保持原值）"),
        Patch(facecolor=RED, edgecolor=EDGE, label="与阻断冲突的占用"),
        Patch(facecolor=BLUE, edgecolor=EDGE, label="改写后的占用"),
        Patch(facecolor=BLOCK, edgecolor=RED, hatch="////", label="阻断时段"),
    ], loc="lower center", ncol=5, fontsize=7.5, frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(OUT + ".pdf")
    fig.savefig(OUT + ".png", dpi=200)
    print("wrote", OUT + ".pdf", "conflicts", before, after)


if __name__ == "__main__":
    main()
