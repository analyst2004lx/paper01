"""算例数据模型与载入(规格文档 3.1 / 建模文档 H 节)。

Instance data model and loading (specification section 3.1 / modeling document section H).
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

OpKey = Tuple[int, int]  # (job, op_index),op_index 从 1 起 / (job, op_index); op_index starts at 1


@dataclass
class Instance:
    name: str
    delta_return: int                       # 1=成品回运计入 makespan;0=不回运变体
    # 1 = finished-goods return haul counts in makespan; 0 = the no-return variant
    job_ids: List[int]
    num_ops: Dict[int, int]                 # job -> 实工序数 n(j) / job -> number of real operations n(j)
    machine_node: Dict[int, str]            # machine -> 取放节点 / machine -> pickup/dropoff node
    proc_time: Dict[OpKey, Dict[int, float]]  # (j,i) -> {m: t^P},缺失即不在 Ω 内
    # (j,i) -> {m: t^P}; a missing entry is outside Ω
    num_agvs: int
    lu_node: str
    nodes: List[str]
    corridors: List[dict]                   # {u, v, time}
    # 直接给定的取放点两两行驶时间矩阵,**绕过最短路计算**(规格 12.4 第 2 项)。
    # 仅用于公开基准的退化对标:文献只发布一张位置对–时长矩阵,而该矩阵可能是
    # 有向的、甚至不满足三角不等式(实测 HF 的 3-M / 7-M 两个随机布局即如此),
    # 这两种情形都无法由任何"无向走廊图 + 最短路"复现。给定矩阵可逐字复现文献模型。
    # Pairwise travel-time matrix among pickup/dropoff points, given directly and bypassing shortest-path computation (spec 12.4, item 2).
    # Used only for the degenerate benchmark on public instances: the literature publishes one location-pair duration matrix, which may be
    # directed or may violate the triangle inequality (the two random HF layouts 3-M / 7-M do, as measured).
    # Neither case can be reproduced by any "undirected corridor graph + shortest paths". The given matrix reproduces the published model verbatim.
    ideal_dist: Optional[Dict[str, Dict[str, float]]] = None
    # 成品库;None 表示与毛坯库 lu_node 为同一节点(旧算例)
    # Finished-goods store; None means it coincides with the raw store lu_node (legacy instances).
    out_node: Optional[str] = None
    # 节点模型(库区不限、机器容量 c、路口容量 1)是否启用;旧算例为 False,节点不预约
    # Whether the node model is on (stores unlimited, machine capacity c, junction capacity 1).
    node_model: bool = False
    machine_capacity: Optional[int] = 2     # 机器节点容量 c(含交接中的车);None = 不限
    node_headway: float = 0.0               # 节点净空时距 h;论文 v3 起取 0(旧结果为 0.5)

    def __post_init__(self) -> None:
        if self.out_node is None:
            self.out_node = self.lu_node

    # ---- 派生量 ----
    # Derived quantities
    def eligible(self, j: int, i: int) -> List[int]:
        """工序 O_ji 的可用机器集合 Ω_ji。

        Eligible machine set Ω_ji of operation O_ji.
        """
        return sorted(self.proc_time[(j, i)].keys())

    def real_ops(self) -> List[OpKey]:
        return [(j, i) for j in self.job_ids for i in range(1, self.num_ops[j] + 1)]

    def os_job_counts(self) -> Dict[int, int]:
        """OS 段中每个工件出现的次数(δ_return=1 时含回运伪工序,规格 6.1)。

        How many times each job appears in the OS segment (includes the return-haul pseudo-operation when δ_return=1; spec 6.1).
        """
        extra = 1 if self.delta_return else 0
        return {j: self.num_ops[j] + extra for j in self.job_ids}

    def is_pseudo(self, j: int, i: int) -> bool:
        return i == self.num_ops[j] + 1

    @property
    def num_machines(self) -> int:
        return len(self.machine_node)


def load_instance(path: str) -> Instance:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return parse_instance(data)


def parse_instance(data: dict) -> Instance:
    proc: Dict[OpKey, Dict[int, float]] = {}
    for key, row in data["proc_time"].items():
        m = re.match(r"\((\d+)\s*,\s*(\d+)\)", key)
        if not m:
            raise ValueError(f"非法工序键: {key}")
        j, i = int(m.group(1)), int(m.group(2))
        proc[(j, i)] = {int(mm): float(t) for mm, t in row.items()}

    num_ops = {job["id"]: job["num_ops"] for job in data["jobs"]}
    for j, n in num_ops.items():
        for i in range(1, n + 1):
            if (j, i) not in proc:
                raise ValueError(f"缺少工序 ({j},{i}) 的加工时间")
            if not proc[(j, i)]:
                raise ValueError(f"工序 ({j},{i}) 的 Ω 为空")

    net = data["network"]
    raw_dist = net.get("ideal_dist")
    dist = None
    if raw_dist is not None:
        dist = {a: {b: float(t) for b, t in row.items()} for a, row in raw_dist.items()}
        missing = [(a, b) for a in net["nodes"] for b in net["nodes"]
                   if a != b and b not in dist.get(a, {})]
        if missing:
            raise ValueError(f"ideal_dist 缺少 {len(missing)} 个节点对,首个: {missing[0]}")
    node_cfg = net.get("node_model")
    cap = node_cfg.get("machine_capacity", 2) if node_cfg else None
    return Instance(
        name=data.get("name", "unnamed"),
        delta_return=int(data.get("delta_return", 1)),
        job_ids=sorted(num_ops.keys()),
        num_ops=num_ops,
        machine_node={mac["id"]: mac["node"] for mac in data["machines"]},
        proc_time=proc,
        num_agvs=int(data["num_agvs"]),
        lu_node=net["lu_node"],
        nodes=list(net["nodes"]),
        corridors=list(net["corridors"]),
        ideal_dist=dist,
        out_node=net.get("out_node"),
        node_model=node_cfg is not None,
        machine_capacity=None if cap is None else int(cap),
        node_headway=float(node_cfg.get("headway", 0.0)) if node_cfg else 0.0,
    )


def feature_params(inst: Instance, ideal_dist: Dict[str, Dict[str, float]],
                   net=None) -> dict:
    """实例特征参数(建模文档 H 五节):T̄t/T̄p、异构度、柔性度、NA/NM。

    传入 net(Network)时附加结构指标 funnel_share / lu_min_cut(规格 12.3):
    用于刻画"决策无关拥堵"占比,是拥堵度因子必须与之并列报告的量。

    Instance feature parameters (modeling document H, section 5): T̄t/T̄p, heterogeneity, flexibility, and NA/NM.

    When net (a Network) is passed in, structural indicators funnel_share / lu_min_cut are added (spec 12.3). They describe the share of decision-independent congestion, which must be reported alongside the congestion factor.
    """
    # 平均加工时间(全部行内非空项) / Mean processing time (all nonempty in-row entries)
    all_times = [t for row in inst.proc_time.values() for t in row.values()]
    tp_bar = sum(all_times) / len(all_times)

    # 取放点(机器节点 + 毛坯库 + 成品库)两两平均最短路时间
    # Mean pairwise shortest-path time among pickup/dropoff points (machine nodes + both stores)
    points = sorted(set(inst.machine_node.values()) | {inst.lu_node, inst.out_node})
    dists = [ideal_dist[a][b] for a in points for b in points if a != b]
    tt_bar = sum(dists) / len(dists) if dists else 0.0

    # 异构度:各行(工序)非空项变异系数的平均值
    # Heterogeneity: mean coefficient of variation of nonempty entries in each row (operation)
    cvs = []
    for row in inst.proc_time.values():
        vals = list(row.values())
        if len(vals) >= 2:
            mean = sum(vals) / len(vals)
            std = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
            cvs.append(std / mean if mean > 0 else 0.0)
        else:
            cvs.append(0.0)
    heterogeneity = sum(cvs) / len(cvs)

    # 柔性度:平均 |Ω| / NM / Flexibility: mean |Ω| / NM
    flex = sum(len(row) for row in inst.proc_time.values()) / len(inst.proc_time) / inst.num_machines

    out = {
        "Tt_over_Tp": round(tt_bar / tp_bar, 4) if tp_bar > 0 else None,
        "heterogeneity": round(heterogeneity, 4),
        "flexibility": round(flex, 4),
        "NA_over_NM": round(inst.num_agvs / inst.num_machines, 4),
        "num_jobs": len(inst.job_ids),
        "num_machines": inst.num_machines,
        "num_agvs": inst.num_agvs,
        "num_real_ops": len(inst.real_ops()),
        "num_nodes": len(inst.nodes),
        "num_corridors": len(inst.corridors),
    }
    if net is not None:
        out.update(net.structural_features(list(inst.machine_node.values())))
    return out


def simple_lower_bound(inst: Instance, net) -> dict:
    """零成本的 makespan 复合下界(规格 F3 / 13.6 优先级 2 的廉价首版)。

    三个分量各自都是合法松弛,取最大值:

    1. `job_chain`  逐工件:首道送达的最短行程 + 各工序在其 Ω 内的最小加工时间
       之和 + 成品回运的最短行程。松弛掉了换机运输(其时间 >= 0)与任何排队;
    2. `machine_load` 总加工量按机器数摊分:sum_op min_m t^P / NM。松弛掉了
       工艺先后与运输;
    3. `lu_cut`    LU 漏斗的通行能力界(见 Network.lu_cut_bound)。

    三者互不支配:1 抓最长工件,2 抓总负载,3 抓路网咽喉。**这不是紧下界**,
    只用于给出"还有多少空间"的量级判断,以及回归时防止出现不可能的解。

    A zero-cost composite lower bound on makespan (spec F3 / a cheap first version of the priority-2 item in 13.6).

    Each of the three components is a valid relaxation; the bound is their maximum:

    1. `job_chain`  per job: shortest trip to deliver the first operation + the sum of each operation's minimum processing time inside its Ω + the shortest finished-goods return trip. Changeover travel (time >= 0) and all queueing are relaxed away;
    2. `machine_load`  total processing load shared across machines: sum_op min_m t^P / NM. Precedence and travel are relaxed away;
    3. `lu_cut`    the LU-funnel throughput bound (see Network.lu_cut_bound).

    None dominates the others: (1) catches the longest job, (2) the total load, and (3) the road-network bottleneck. This is not a tight lower bound. It only indicates the order of magnitude of remaining room, and it guards regression tests against impossible solutions.
    """
    lu, out = inst.lu_node, inst.out_node
    dist = net.ideal_dist

    chain = 0.0
    for j in inst.job_ids:
        n = inst.num_ops[j]
        first = min(dist[lu][inst.machine_node[m]] for m in inst.eligible(j, 1))
        body = sum(min(inst.proc_time[(j, i)].values()) for i in range(1, n + 1))
        back = (min(dist[inst.machine_node[m]][out] for m in inst.eligible(j, n))
                if inst.delta_return else 0.0)
        chain = max(chain, first + body + back)

    load = sum(min(row.values()) for row in inst.proc_time.values()) / inst.num_machines
    cut = net.store_cut_bound(list(inst.machine_node.values()),
                              len(inst.job_ids), inst.delta_return, out_node=out)

    return {
        "job_chain": round(chain, 4),
        "machine_load": round(load, 4),
        "lu_cut": round(cut, 4),
        "lower_bound": round(max(chain, load, cut), 4),
    }
