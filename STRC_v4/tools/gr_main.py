"""主数据集上的 GR(热启动全局重调度),供 tab:cheap 总表作参照行。

设置与 cheap_baselines 的 main 套件相同(繁忙走廊整段阻断、t_now=0.35 Cmax),GR 参数与
expand_batch._run_e5 相同(pop=40、热启动、固定前缀解码)。每对另跑一次 R2,核对
完工时间与 cheap_baselines.csv 一致,以确认两份数据是同一批输入。

用法:
    py -m tools.gr_main --budget-sec 2

GR (warm-start global rescheduling) on the main data set, as the reference row of tab:cheap.
Same protocol as the main suite of cheap_baselines and same GR settings as expand_batch._run_e5.
R2 is rerun once per pair and its makespan is checked against cheap_baselines.csv.
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics as st

from tools.cheap_baselines import EPS, ROOT, _SEEDS, _instances, _row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget-sec", type=float, default=2.0)
    ap.add_argument("--t-now-frac", type=float, default=0.35)
    ap.add_argument("--out", default="experiments/gr_main.csv")
    args = ap.parse_args()

    from algorithm.clbs_bridge import Network, load_instance
    from algorithm.disturbance import Disturbance
    from algorithm.repair import precompute_dependence, repair_with_strc
    from algorithm.resolve import resolve_r0
    from algorithm.schedule_io import build_baseline, pick_busy_corridor

    with open(os.path.join(ROOT, "experiments", "cheap_baselines.csv"), encoding="utf-8") as f:
        ref = {(r["instance"], int(r["seed"])): r for r in csv.DictReader(f) if r["arm"] == "R2"}

    rows, wtl = [], [0, 0, 0]
    for name, path in _instances():
        inst = load_instance(path)
        net = Network(inst.nodes, inst.corridors, inst.lu_node)
        net.check_reachability()
        for seed in _SEEDS:
            bundle = build_baseline(inst, net, seed=seed, mode="heuristic")
            t_now = args.t_now_frac * bundle.makespan
            cid, t0, t1, _ = pick_busy_corridor(bundle.reservations, t_now=t_now)
            dist = Disturbance(type="corridor_block", t_now=t_now, corridor=cid,
                               t_start=t0, t_end=t1)
            precompute_dependence(bundle)
            r2 = repair_with_strc(inst, net, bundle, dist, expand_on_fail=False)
            old = ref[(name, seed)]
            if (abs(r2.makespan - float(old["makespan"])) > EPS
                    or abs(bundle.makespan - float(old["makespan_ref"])) > EPS):
                raise RuntimeError(f"R2 differs from cheap_baselines.csv: {name} s={seed}")
            gr = resolve_r0(inst, net, bundle, dist, budget_sec=args.budget_sec,
                            seed=seed, hot=True, pop=40)
            row = _row(name, seed, "GR", gr, bundle, t_now)
            row["generations"] = (gr.meta or {}).get("generations")
            row["budget_sec"] = args.budget_sec
            row["r2_makespan"] = r2.makespan
            rows.append(row)
            if gr.feasible:
                d = gr.makespan - r2.makespan
                wtl[0 if d < -EPS else 2 if d > EPS else 1] += 1
            print(f"  {name:<16} s={seed:<6} GR={gr.makespan} R2={r2.makespan} "
                  f"{gr.wall_ms:.0f}ms gens={row['generations']}", flush=True)

    out = os.path.join(ROOT, args.out)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    ok = [r for r in rows if r["feasible"]]
    deg = [r["makespan"] / r["makespan_ref"] - 1 for r in ok]
    ratio = [r["wall_ms"] / float(ref[(r["instance"], r["seed"])]["wall_ms"]) for r in ok]
    print(f"\nfeasible {len(ok)}/{len(rows)}  wall median {st.median(r['wall_ms'] for r in rows):.1f} ms"
          f"  degradation {st.mean(deg):.4f}  res_frac {st.mean(r['res_frac'] for r in ok):.4f}"
          f"  GR vs R2 w/t/l {wtl}  past_changed>0: {sum(1 for r in ok if r['past_changed'])}"
          f"  wall ratio GR/R2 {min(ratio):.0f}-{max(ratio):.0f} median {st.median(ratio):.0f}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
