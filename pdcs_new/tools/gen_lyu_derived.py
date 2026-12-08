"""由 Lyu 等(2019)第二组测试问题衍生的算例集(原样档 + 加压档)。

用法(pdcs_new/ 目录下):

    py -m tools.gen_lyu_derived                # 写入 input/lyu/raw/ 与 input/lyu/stress/
    py -m tools.gen_lyu_derived --list         # 只打印特征表,不落盘
    py -m tools.gen_lyu_derived --tiers raw

数据来源(只读,不改动):
    database/raw/tjsp_toolset/data/benchmarks/lyu2019/jobs/<k>machines/<p>.data
    database/raw/tjsp_toolset/data/benchmarks/lyu2019/layouts/<k>machines/<l>.data
即 van Os 配套工具集 TUE-EE-ES/TJSP-toolset(提交 db90a81)对 Lyu 等(2019)Table 7
(工件集)与 Figures 10--15(布局)的机读编码;`database/README.md` 第八节记有与原文的
逐项核对。问题号 -> 布局号与各问题的车队规模取自同一工具集的实验清单
`experimental-results/lyu2019-results-900-5/experiments/EX<p><l>-<A>.data`
(共 57 个,与 Lyu 的 Table 6 相同的 14 个问题 × 3--5 档车数)。

两档的取法:

- 原样档 raw:工件、工序、可选机器与加工时间**逐位**取自 Lyu;布局取自 Lyu;
  车数取 Lyu 的各档。原文未发表逐段时长,按 van Os 的口径取网格边 1 个时间单位;
  机器与两库按本文假设 6 经支线挂在网格节点上,支线取 0.5。节点容量取 c=1
  (与 Lyu 约束 (11)"一个节点同时只容一辆车"一致),净空 h=0(原文无此项)。
- 加压档 stress:工件数据与布局同 raw,**只放大运输时间**(全部走廊乘同一系数,
  按 0.5 取整),使 T̄t/T̄p 落在 4.0 附近,与主实验受控算例同一标定值;节点模型取
  主实验默认 c=2、h=0.5。加工时间不缩放:Lyu 的工时多在 4--18 之间,缩到
  T̄t/T̄p=4.0 会被取整成 1--2,备选机之间的工时差就丢了。

两档都**不可**与 Lyu 或 van Os 的参照值比较:边权、支线、节点容量与走廊整段互锁
都与其模型不同(见 database/README.md 第八节)。成品回运 delta_return=1
(Lyu 计入成品入库,van Os 布局末节点为卸货站)。

Instance set derived from the second group of test problems of Lyu et al. (2019): a raw tier and a stress tier.

Usage (from the pdcs_new/ directory):

    py -m tools.gen_lyu_derived                # write input/lyu/raw/ and input/lyu/stress/
    py -m tools.gen_lyu_derived --list         # print the feature table only, do not write files
    py -m tools.gen_lyu_derived --tiers raw

Data sources (read-only) are the machine-readable encodings of Lyu et al. (2019) Table 7 (job sets) and Figures 10--15 (layouts) in the van Os companion toolset TUE-EE-ES/TJSP-toolset (commit db90a81); `database/README.md` Section 8 records the item-by-item check against the source. The problem -> layout map and the fleet sizes of each problem come from the experiment list of the same toolset, `experimental-results/lyu2019-results-900-5/experiments/EX<p><l>-<A>.data` (57 files: the same 14 problems as Lyu's Table 6 × 3--5 fleet sizes).

Tiers:

- raw: jobs, operations, eligible machines and processing times are taken entry for entry from Lyu; the layout is Lyu's; fleet sizes are Lyu's. Per-segment times were never published, so grid edges take 1 time unit as in van Os; machines and both stores hang off grid nodes on spurs (assumption 6 of the paper) of 0.5. Node capacity c=1 (Lyu's constraint (11): one vehicle per node), clearance h=0 (not in the source).
- stress: same jobs and layout as raw; **only transport times are scaled** (every corridor by one factor, rounded to 0.5) so that T̄t/T̄p is near 4.0, the calibration value of the controlled instances of the main experiment; node model c=2, h=0.5 as in the main experiment. Processing times are not scaled: Lyu's times are mostly 4--18, and scaling them to T̄t/T̄p=4.0 would round them to 1--2 and erase the time differences between alternative machines.

Neither tier may be compared with the reference values of Lyu or van Os: edge weights, spurs, node capacities and whole-corridor interlock all differ from their models (see database/README.md Section 8). delta_return=1 (Lyu counts the delivery to the finished-goods store; the last node of a van Os layout is the unloading station).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from algorithm.generator import PUB_LAYOUTS, InstanceSpec, _LAYOUTS, measure
from algorithm.network import Network

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SRC = os.path.join(ROOT, "database", "raw", "tjsp_toolset", "data", "benchmarks", "lyu2019")
OUT_DIR = os.path.join(ROOT, "input", "lyu")
TOOLSET_COMMIT = "db90a81258e5fa297980da32812eafeba43d3908"

# 问题号 -> (布局号, 车数各档),逐项抄自 experimental-results/lyu2019-results-900-5/experiments/
# Problem id -> (layout id, fleet sizes), copied item by item from experimental-results/lyu2019-results-900-5/experiments/
PROBLEMS: Dict[int, Tuple[int, List[int]]] = {
    1: (1, [1, 2, 3]),
    2: (2, [1, 2, 3, 4]),
    3: (2, [1, 2, 3, 4]),
    4: (3, [1, 2, 3, 4]),
    5: (3, [1, 2, 3, 4, 5]),
    6: (4, [1, 2, 3, 4]),
    7: (4, [1, 2, 3, 4, 5]),
    8: (4, [2, 3, 4, 5]),
    9: (5, [2, 3, 4, 5]),
    10: (5, [3, 4, 5, 6]),
    11: (5, [3, 4, 5, 6, 7]),
    12: (6, [2, 3]),
    13: (6, [3, 4, 5, 6, 7]),
    14: (6, [4, 5, 6, 7]),
}

TIERS = {
    "raw":    dict(grid_time=1.0, grid_spur_time=0.5, machine_capacity=1,
                   node_headway=0.0, tt_tp_target=None),
    "stress": dict(grid_time=1.0, grid_spur_time=0.5, machine_capacity=2,
                   node_headway=0.5, tt_tp_target=4.0),
}


def _ints(line: str) -> List[int]:
    # 14.data 第 8 行末尾多一个右括号;括号只作分组,去掉后按空白切分即可
    # Line 8 of 14.data has one extra closing parenthesis; parentheses only group, so drop them and split.
    return [int(t) for t in re.sub(r"[()]", " ", line).split()]


def _find(kind: str, idx: int) -> str:
    base = os.path.join(SRC, kind)
    for sub in sorted(os.listdir(base)):
        path = os.path.join(base, sub, f"{idx}.data")
        if os.path.isfile(path):
            return path
    raise FileNotFoundError(f"{kind}/*/{idx}.data 不存在")


def read_jobs(p: int) -> Tuple[int, int, Dict[Tuple[int, int], Dict[int, float]], List[int]]:
    """返回 (首行机器数, 实际用到的最大机器号, proc_time, 各工件工序数)。

    12.data 首行写 7 台机器,却用到机器 8,且位于 8machines/、配 8 机的布局 6;
    van Os 的实验文件 EX126-* 也原样沿用首行的 7。故机器数以布局为准,首行只记录。
    The header of 12.data says 7 machines but uses machine 8, sits in 8machines/ and goes with
    the 8-machine layout 6; van Os's EX126-* files keep the header 7 verbatim. The machine count
    is therefore taken from the layout, and the header is only recorded.
    """
    with open(_find("jobs", p), encoding="utf-8") as fp:
        lines = [ln for ln in fp.read().splitlines() if ln.strip()]
    n_jobs, n_mach_header = _ints(lines[0])
    if len(lines) - 1 != n_jobs:
        raise ValueError(f"问题 {p}: 首行写 {n_jobs} 个工件,实有 {len(lines) - 1} 行")
    proc: Dict[Tuple[int, int], Dict[int, float]] = {}
    n_ops: List[int] = []
    for j, line in enumerate(lines[1:], start=1):
        v = _ints(line)
        k, pos = v[0], 1
        for i in range(1, k + 1):
            nc = v[pos]
            pos += 1
            row = {}
            for _ in range(nc):
                m, d = v[pos], v[pos + 1]
                pos += 2
                if m < 1 or m in row:
                    raise ValueError(f"问题 {p} 工件 {j} 工序 {i}: 机器号 {m} 非法或重复")
                row[m] = float(d)
            proc[(j, i)] = row
        if pos != len(v):
            raise ValueError(f"问题 {p} 工件 {j}: 行尾多出 {len(v) - pos} 个数")
        n_ops.append(k)
    max_m = max(m for row in proc.values() for m in row)
    return n_mach_header, max_m, proc, n_ops


def read_layout(l: int) -> dict:
    with open(_find("layouts", l), encoding="utf-8") as fp:
        lines = [ln for ln in fp.read().splitlines() if ln.strip()]
    rows, cols = (int(x) for x in lines[0].split("x"))
    pts = _ints(lines[1])
    flat = _ints(lines[2]) if len(lines) > 2 else []
    lay = {"grid_rows": rows, "grid_cols": cols, "grid_lu_node": pts[0],
           "grid_machine_nodes": pts[1:-1], "grid_out_node": pts[-1],
           "grid_removed_edges": [flat[i:i + 2] for i in range(0, len(flat), 2)]}
    ref = PUB_LAYOUTS[f"LyuL{l}"]
    for key in ("grid_rows", "grid_cols", "grid_lu_node", "grid_machine_nodes",
                "grid_removed_edges"):
        if lay[key] != ref[key]:
            raise ValueError(f"布局 {l} 的 {key} 与 PUB_LAYOUTS 不一致: {lay[key]} != {ref[key]}")
    if lay["grid_out_node"] != rows * cols:
        raise ValueError(f"布局 {l} 卸货站 {lay['grid_out_node']} 不是网格末节点")
    return lay


def _tt_tp(nodes, corridors, lu, out, machine_nodes, proc) -> float:
    net = Network(nodes, corridors, lu)
    pts = sorted(set(machine_nodes) | {lu, out})
    ds = [net.ideal_dist[a][b] for a in pts for b in pts if a != b]
    vals = [t for row in proc.values() for t in row.values()]
    return (sum(ds) / len(ds)) / (sum(vals) / len(vals))


def build(p: int, num_agvs: int, tier: str) -> dict:
    l, _ = PROBLEMS[p]
    n_mach_header, max_m, proc, n_ops = read_jobs(p)
    lay = read_layout(l)
    n_mach = len(lay["grid_machine_nodes"])
    if max_m > n_mach or (n_mach_header != n_mach and p != 12):
        raise ValueError(f"问题 {p}: 首行 {n_mach_header} 台、用到机器 {max_m},"
                         f"布局 {l} 有 {n_mach} 个机器节点")
    cfg = dict(TIERS[tier])
    target = cfg.pop("tt_tp_target")
    spec = InstanceSpec(num_jobs=len(n_ops), num_machines=n_mach, num_agvs=num_agvs,
                        ops_per_job=max(n_ops), layout="pubgrid",
                        heterogeneity=None, flexibility=None, tt_tp_target=target,
                        delta_return=1, seed=0, tag=f"lyu-{tier}",
                        pub_source=f"Lyu2019-P{p}-L{l}", **lay, **cfg)
    nodes, corridors, machine_nodes, lu, out = _LAYOUTS["pubgrid"](spec)

    scale = 1.0
    if target:
        scale = target / _tt_tp(nodes, corridors, lu, out, machine_nodes, proc)
        corridors = [dict(c, time=max(0.5, round(c["time"] * scale * 2) / 2))
                     for c in corridors]

    data = {
        "name": f"Lyu-P{p}-L{l}-A{num_agvs}-{tier}",
        "delta_return": spec.delta_return,
        "jobs": [{"id": j, "num_ops": k} for j, k in enumerate(n_ops, start=1)],
        "machines": [{"id": m + 1, "node": machine_nodes[m]} for m in range(n_mach)],
        "proc_time": {f"({j},{i})": {str(m): t for m, t in sorted(row.items())}
                      for (j, i), row in sorted(proc.items())},
        "num_agvs": num_agvs,
        "network": {"lu_node": lu, "out_node": out, "nodes": nodes,
                    "corridors": corridors,
                    "node_model": {"machine_capacity": spec.machine_capacity,
                                   "headway": spec.node_headway}},
        "_spec": dict(spec.__dict__, transport_scale=scale),
        "_source": {
            "dataset": "Lyu et al. (2019) IEEE Access 7, doi:10.1109/ACCESS.2019.2919109, "
                       "second set of computational experiments (Table 6/7, Figures 10-15)",
            "encoding": f"TUE-EE-ES/TJSP-toolset@{TOOLSET_COMMIT}",
            "jobs_file": os.path.relpath(_find("jobs", p), ROOT).replace(os.sep, "/"),
            "layout_file": os.path.relpath(_find("layouts", l), ROOT).replace(os.sep, "/"),
            "problem": p, "layout": l, "tier": tier,
            "header_machines": n_mach_header,
            "kept": "jobs, operations, eligible machines, processing times, layout topology, fleet size",
            "added": ("unit grid edges (van Os convention), 0.5 spurs to machines and stores, "
                      "node capacities, whole-corridor interlock"
                      + ("; corridor times scaled to T̄t/T̄p≈4.0, c=2, h=0.5" if target
                         else "; c=1, h=0")),
        },
    }
    measure(data)
    return data


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Lyu 2019 衍生算例生成器")
    ap.add_argument("--tiers", nargs="+", default=list(TIERS), choices=list(TIERS))
    ap.add_argument("--problems", type=int, nargs="+", default=sorted(PROBLEMS))
    ap.add_argument("--out", default=OUT_DIR, help="输出根目录(其下按档分子目录)")
    ap.add_argument("--list", action="store_true", help="只打印特征表,不写文件")
    return ap.parse_args()


_COLS = ("算例", "工件", "工序", "机器", "节点", "走廊", "运输放大", "H实测", "F实测",
         "Tt/Tp", "下界")


def main() -> int:
    args = parse_args()
    rows = []
    for tier in args.tiers:
        out_dir = os.path.join(args.out, tier)
        if not args.list:
            os.makedirs(out_dir, exist_ok=True)
        for p in args.problems:
            for a in PROBLEMS[p][1]:
                data = build(p, a, tier)
                f = data["_features"]
                rows.append((data["name"], len(data["jobs"]), len(data["proc_time"]),
                             len(data["machines"]), len(data["network"]["nodes"]),
                             len(data["network"]["corridors"]),
                             f"{data['_spec']['transport_scale']:.2f}",
                             f["heterogeneity"], f["flexibility"], f["Tt_over_Tp"],
                             f["lower_bound"]))
                if not args.list:
                    with open(os.path.join(out_dir, f"{data['name']}.json"), "w",
                              encoding="utf-8") as fp:
                        json.dump(data, fp, ensure_ascii=False, indent=2)

    widths = [max(len(str(r[i])) for r in [_COLS] + rows) for i in range(len(_COLS))]
    line = "  ".join(str(c).ljust(w) for c, w in zip(_COLS, widths))
    print(line)
    print("-" * len(line))
    for r in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    print(f"\n共 {len(rows)} 个算例"
          + (f",已写入 {os.path.relpath(args.out, ROOT)}{os.sep}<档>" if not args.list
             else "(--list 模式,未落盘)"))
    print("口径提醒:两档都不可与 Lyu 或 van Os 的参照值比较(边权、支线、节点容量与走廊互锁不同)。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
