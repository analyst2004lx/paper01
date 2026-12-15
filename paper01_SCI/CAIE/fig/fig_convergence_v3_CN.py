# -*- coding: utf-8 -*-
"""收敛曲线中文版，输出 fig_convergence_closedloop_v3_CN（v3 专用）。

纵轴只画可实现的完工时间：PDCS-R、PDCS 为迄今最好值曲线；OL 与 TS 共用同一次
搜索且早停，只在早停时刻标出执行后的值，并以点线延伸到预算末端。OL 搜索时的
代理目标不画，因为它与其余曲线不是同一个量。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _style import (COL, FS_ANNOT, FS_LEG, by, load_output,  # noqa: E402
                    mean, plt, save, span, use_cjk)
import fig_convergence as src  # noqa: E402

use_cjk()

HINT = src.HINT
CURVES = [("B1", "#6baed6", "-", "PDCS-R"),
          ("B2", "#08519c", "-", "PDCS")]
STOPPED = [("B0", "#525252", "X", "OL"),
           ("B0+", "#969696", "P", "TS")]


def envelope_all_seeds(rows):
    """Like fig_convergence.step_envelope, but a grid point is drawn only once
    every seed has logged its first generation: averaging over whichever seeds
    happen to have started makes the mean jump *up* when a slower seed joins."""
    per_seed = {k: sorted(rs, key=lambda r: r["t_sec"]) for k, rs in by(rows, "seed").items()}
    tmax = max(r["t_sec"] for r in rows)
    out = []
    for i in range(1, 241):
        t = tmax * i / 240.0
        vals = []
        for rs in per_seed.values():
            cur = None
            for r in rs:
                if r["t_sec"] > t:
                    break
                cur = r["best"]
            if cur is not None:
                vals.append(cur)
        if len(vals) == len(per_seed):
            lo, hi = span(vals)
            out.append((t, mean(vals), lo, hi))
    return out


def main() -> None:
    want = sys.argv[1] if len(sys.argv) > 1 else None
    conv = load_output("ladder_convergence.csv", HINT)
    cost = load_output("ladder_cost.csv", HINT)
    cases = sorted({r["case"] for r in conv})
    case = want or ("A funnel" if "A funnel" in cases else cases[0])
    if case not in cases:
        raise SystemExit("算例 %r 不在收敛数据里,可选:%s" % (case, cases))
    conv = [r for r in conv if r["case"] == case]
    cost = [r for r in cost if r["case"] == case]

    fig, ax = plt.subplots(figsize=(COL, 2.4))
    tmax = max(r["t_sec"] for r in conv)

    first = {}
    for arm, colour, ls, label in CURVES:
        pts = envelope_all_seeds([r for r in conv if r["arm"] == arm])
        if pts:
            src.band(ax, pts, colour)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], ls,
                    color=colour, label=label)
            first[arm] = pts[0]

    for arm, colour, marker, label in STOPPED:
        rows = [r for r in cost if r["arm"] == arm]
        if not rows:
            continue
        t_stop = mean([r["runtime_sec"] for r in rows])
        y = mean([r["makespan"] for r in rows])
        ax.plot([t_stop, tmax], [y, y], ls=(0, (1, 1.5)), color=colour, linewidth=1.0)
        ax.plot([t_stop], [y], marker, color=colour, markersize=7,
                markeredgecolor="white", markeredgewidth=0.7, zorder=6,
                label="%s（%.0f s 早停）" % (label, t_stop))

    if "B2" in first:
        t0, y0 = first["B2"][:2]
        ax.annotate("PDCS 各种子首代完成\n（单次评价较慢）", xy=(t0, y0),
                    xytext=(0.03, 0.06), textcoords="axes fraction",
                    ha="left", va="bottom", fontsize=FS_ANNOT, color="#08519c",
                    arrowprops=dict(arrowstyle="->", color="#08519c", linewidth=0.7))

    ax.set_xlim(0, tmax * 1.01)
    ax.set_xlabel("运行时间（秒）")
    ax.set_ylabel("迄今最好的可实现 $C_{\\max}$")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False,
              fontsize=FS_LEG, handlelength=1.9, columnspacing=1.2, labelspacing=0.3)
    fig.tight_layout()
    save(fig, "fig_convergence_closedloop_v3_CN")


if __name__ == "__main__":
    main()
