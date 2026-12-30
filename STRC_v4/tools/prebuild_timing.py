"""主批次上预先建立预约依赖图的耗时(扰动到来前完成,不计入修复耗时)。

每个「算例--随机种子对」在新建的基线排程上调用一次 precompute_dependence 计时,
结果写入 experiments/prebuild_timing.csv。

Time to prebuild the reservation dependence graph on the main batch (done before the
disturbance arrives, not counted in the repair time). One timed call of
precompute_dependence per instance--seed pair on a fresh baseline bundle; results go to
experiments/prebuild_timing.csv.

用法 / Usage: py -m tools.prebuild_timing   (在 STRC_v4/ 目录内 / inside STRC_v4/)
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics as st
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="42,7,2024,99,123,13,1,777,31415,8")
    ap.add_argument("--out", default=os.path.join(ROOT, "experiments", "prebuild_timing.csv"))
    args = ap.parse_args()

    from algorithm.clbs_bridge import Network, load_instance
    from algorithm.repair import precompute_dependence
    from algorithm.schedule_io import build_baseline
    from tools.expand_batch import _instances

    rows = []
    for name, path in _instances():
        inst = load_instance(path)
        net = Network(inst.nodes, inst.corridors, inst.lu_node)
        for seed in (int(s) for s in args.seeds.split(",")):
            bundle = build_baseline(inst, net, seed=seed, mode="heuristic")
            t0 = time.perf_counter()
            precompute_dependence(bundle)
            ms = (time.perf_counter() - t0) * 1000.0
            rows.append({"instance": name, "seed": seed,
                         "n_reservations": len(bundle.reservations),
                         "prebuild_ms": round(ms, 3)})
            print(f"  {name} seed={seed} |R|={len(bundle.reservations)} {ms:.3f} ms")

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ms = [r["prebuild_ms"] for r in rows]
    print(f"n={len(ms)} median={st.median(ms):.2f} ms max={max(ms):.2f} ms -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
