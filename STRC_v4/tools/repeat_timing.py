"""毫秒量级方法的重复计时:整套实验轮流跑 N 遍,耗时取逐行中位数。

各方法都是确定性的,重复只影响耗时列;其余各列逐遍核对必须完全一致,否则报错。
按「遍」轮流而不是同一行连跑 N 次,以免机器负载的缓慢变化只落在某几行上。
GR 按时间预算运行,不在此列。

用法(STRC_v4/ 下): python -m tools.repeat_timing --reps 5
输出: 覆盖 experiments/ 下 cheap_*.csv、scale_curve.csv、expanded/{e1,e2,e3,e6}*.csv、
pub_layouts/{e1,e2,e3,e4}*.csv,并更新 expanded/scale_compare.csv 中本文方法的各列(GR 各列不动)。
加 --out-dir 则写到别处。

Repeat the millisecond-scale experiments N times in rounds and take the per-row median time;
every non-time column must agree across rounds. GR runs on a time budget and is not repeated.
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import shutil
import statistics as st
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXP = os.path.join(ROOT, "experiments")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

TIME = {"wall_ms", "closure_ms", "R1_wall_ms", "R2_wall_ms", "esc_wall_ms", "strc_wall_ms"}
CHEAP = [(f"cheap_{stem}{suf}", suite, blk)
         for stem, suite in (("baselines", "main"), ("scale", "scale"), ("grid", "grid"))
         for suf, blk in (("_full" if suite != "main" else "", None), ("_L5", "5"), ("_L2", "2"))]
FILES = [f"{n}.csv" for n, _, _ in CHEAP] + ["scale_curve.csv", "scale_compare_strc.csv"] + [
    os.path.join("expanded", f) for f in ("e1_miss.csv", "e2_containment.csv", "e3_boundary.csv", "e6_types.csv")] + [
    os.path.join("pub_layouts", f) for f in ("e1_miss.csv", "e2_containment.csv", "e3_boundary.csv", "e4_structure.csv")]


def read(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(p, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def phi_strc(out):
    """扰动规模扫描中本文方法的一遍运行(设置同 expand_batch._run_scale)。"""
    from algorithm.clbs_bridge import Network, load_instance
    from algorithm.repair import precompute_dependence, repair_with_strc
    from algorithm.schedule_io import build_baseline
    from tools.expand_batch import _instances
    from tools.scale_compare import _future_ops_by_reservation, _make_dist, _reservations_of_ops
    rows, paths, nets = [], dict(_instances()), {}
    for r in read(os.path.join(EXP, "expanded", "scale_compare.csv")):
        n = r["instance"]
        if n not in nets:
            i = load_instance(paths[n])
            nets[n] = (i, Network(i.nodes, i.corridors, i.lu_node))
        inst, net = nets[n]
        b = build_baseline(inst, net, seed=int(r["seed"]), mode="heuristic")
        t_now = 0.35 * b.makespan
        fut = _future_ops_by_reservation(b.reservations, t_now)
        k = min(len(fut), max(1, int(math.ceil(float(r["phi"]) * len(fut)))))
        d = _make_dist(t_now, _reservations_of_ops(b.reservations, set(fut[:k]), t_now=t_now))
        precompute_dependence(b)
        rep = repair_with_strc(inst, net, b, d, expand_on_fail=True)
        rows.append({"instance": n, "seed": r["seed"], "phi": r["phi"], "n_closure": rep.closure_size,
                     "n_W": rep.meta.get("n_W0"), "n_replan": rep.meta.get("replan_tasks"),
                     "strc_feasible": rep.feasible, "strc_makespan": rep.makespan,
                     "strc_wall_ms": round(rep.wall_ms, 2), "strc_scope_rounds": rep.meta.get("scope_rounds")})
    write(out, rows)


def one_round(d):
    py = [sys.executable, "-m"]
    jobs = [["tools.cheap_baselines", "--suite", s, "--out", os.path.join(d, f"{n}.csv")]
            + (["--block-len", b] if b else []) for n, s, b in CHEAP]
    jobs += [["tools.scale_curve", "--out", os.path.join(d, "scale_curve.csv")],
             ["tools.expand_batch", "--skip-scale", "--skip-e5", "--out-dir", os.path.join(d, "expanded")],
             ["tools.pub_batch", "--skip-e5", "--out-dir", os.path.join(d, "pub_layouts")],
             ["tools.repeat_timing", "--phi-only", os.path.join(d, "scale_compare_strc.csv")]]
    for j in jobs:
        subprocess.run(py + j, cwd=ROOT, check=True, stdout=subprocess.DEVNULL,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--out-dir", default=EXP)
    ap.add_argument("--phi-only", default=None, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.phi_only:
        phi_strc(args.phi_only)
        return 0
    tmp = tempfile.mkdtemp(prefix="strc_rep_")
    dirs = []
    for k in range(args.reps):
        dirs.append(os.path.join(tmp, str(k)))
        one_round(dirs[-1])
        print(f"round {k + 1}/{args.reps} done", flush=True)
    for f in FILES:
        reps = [read(os.path.join(d, f)) for d in dirs]
        out = []
        for rows in zip(*reps):
            m = dict(rows[0])
            for c in m:
                if c in TIME:
                    v = [float(r[c]) for r in rows if r[c] not in ("", "None")]
                    m[c] = round(st.median(v), 3) if v else m[c]
                elif len({r[c] for r in rows}) != 1:
                    raise SystemExit(f"{f}: 列 {c} 在各遍之间不一致: {rows}")
            out.append(m)
        if f == "scale_compare_strc.csv":
            f = os.path.join("expanded", "scale_compare.csv")
            old = read(os.path.join(EXP, f))
            assert len(old) == len(out)
            for o, m in zip(old, out):
                assert all(o[c] == m[c] for c in ("instance", "seed", "phi"))
                o.update(m)
                o["speedup"] = round(float(o["r0_wall_ms"]) / float(o["strc_wall_ms"]), 1)
            out = old
        write(os.path.join(args.out_dir, f), out)
    shutil.rmtree(tmp)
    print("wrote", args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
