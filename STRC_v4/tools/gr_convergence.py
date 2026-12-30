"""GR(热启动全局重调度)搜索到收敛需要多久。

E5 给 GR 的时间预算只有 0.2--2 s,远未收敛。本工具在同一扰动协议下让 GR 一直跑,
直到连续 stall_gen 代没有改进(或撞上 cap_sec 上限),记录最后一次改进出现在第几代、
第几秒,作为"收敛所需时间"的实测读数。

用法(STRC/ 目录下):
    py -m tools.gr_convergence --instance congested_8x4x4 --seed 42
    py -m tools.gr_convergence --instance S20x10x10 --seed 7 --cap-sec 3600

How long GR (warm-start global rescheduling) takes to converge.

E5 gives GR budgets of only 0.2--2 s, far from convergence. Under the same disturbance protocol this tool lets GR run until stall_gen consecutive generations bring no improvement (or the cap_sec ceiling is hit), and records the generation and second of the last improvement as the measured "time to converge".

Usage (from STRC/):
    py -m tools.gr_convergence --instance congested_8x4x4 --seed 42
    py -m tools.gr_convergence --instance S20x10x10 --seed 7 --cap-sec 3600
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _path(name: str) -> str:
    from algorithm.clbs_bridge import CLBS_INPUT
    if name in ("example_3x3x2", "congested_8x4x4"):
        return os.path.join(CLBS_INPUT, f"{name}.json")
    k = int(name.split("x")[1])
    return os.path.join(CLBS_INPUT, "ext", f"S{2*k}x{k}x{k}-LD22-H0.3-F0.6-A{k}-s42.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--stall-gen", type=int, default=50)
    ap.add_argument("--cap-sec", type=float, default=3600.0)
    ap.add_argument("--t-now-frac", type=float, default=0.35)
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "experiments", "gr_convergence"))
    args = ap.parse_args()

    from algorithm.clbs_bridge import Network, load_instance
    from algorithm.disturbance import Disturbance
    from algorithm.repair import repair_with_strc
    from algorithm.resolve import resolve_r0
    from algorithm.schedule_io import build_baseline, pick_busy_corridor

    inst = load_instance(_path(args.instance))
    net = Network(inst.nodes, inst.corridors, inst.lu_node)
    bundle = build_baseline(inst, net, seed=args.seed, mode="heuristic")
    t_now = args.t_now_frac * bundle.makespan
    cid, t0, t1, _ = pick_busy_corridor(bundle.reservations, t_now=t_now)
    dist = Disturbance(type="corridor_block", t_now=t_now, corridor=cid,
                       t_start=t0, t_end=t1)
    rep2 = repair_with_strc(inst, net, bundle, dist, expand_on_fail=False)
    rep0 = resolve_r0(inst, net, bundle, dist, budget_sec=args.cap_sec,
                      seed=args.seed, hot=True, pop=40,
                      stall_gen=args.stall_gen, max_gen=10 ** 9)

    hist = rep0.meta["history"] or []
    hsec = rep0.meta["history_sec"] or []
    final = hist[-1] if hist else None
    last_imp = 0
    for i in range(1, len(hist)):
        if hist[i] < hist[i - 1] - 1e-9:
            last_imp = i
    within1 = next((i for i, v in enumerate(hist) if v <= final * 1.01 + 1e-9), None)
    row = {
        "instance": args.instance, "seed": args.seed, "stall_gen": args.stall_gen,
        "cap_sec": args.cap_sec, "stopped_by": rep0.meta.get("stopped_by"),
        "gens": rep0.meta.get("generations"), "decodes": rep0.meta.get("decodes"),
        "total_sec": round(rep0.wall_ms / 1000, 2),
        "sec_per_gen": round(hsec[-1] / len(hsec), 3) if hsec else None,
        "start_cmax": hist[0] if hist else None, "final_cmax": final,
        "feasible": rep0.feasible, "R0_makespan": rep0.makespan,
        "last_improve_gen": last_imp + 1, "last_improve_sec": hsec[last_imp] if hsec else None,
        "within1pct_gen": None if within1 is None else within1 + 1,
        "within1pct_sec": None if within1 is None else hsec[within1],
        "strc_makespan": rep2.makespan, "strc_wall_ms": round(rep2.wall_ms, 2),
    }
    os.makedirs(args.out_dir, exist_ok=True)
    stem = os.path.join(args.out_dir, f"{args.instance}_s{args.seed}")
    with open(stem + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        w.writeheader()
        w.writerow(row)
    with open(stem + "_history.json", "w", encoding="utf-8") as f:
        json.dump({"history": hist, "history_sec": hsec}, f)
    print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
