"""按 engine/ 下生成器(取自 pdcs_new)的布局规则与节点模型重新生成 STRC 实验用算例。

旧算例(clbs/input)把毛坯库与成品库合在一个装卸站 v0,节点无容量。新算例统一为:
毛坯库 v0、成品库 w0 分设两端;机器节点是叶子,经各自的支线接在枢纽或接入路口上;
节点模型:路口容量 1,机器节点容量 c=2(加载时被 clbs_bridge 覆盖为 3),净空时距 h=0,库区不限。

主批次与规模序列为枢纽式布局(机器经支线挂在两个枢纽上,文件名 LD..):
  example_3x3x2   v0-c1-(3)-c2-w0,M1 挂在 c1,M2/M3 挂在 c2;
  congested_8x4x4 v0-c1-(中廊 6)-c2-w0,M1/M2 挂在 c1,M3/M4 挂在 c2;
  S11/S21/S22 与规模阶梯由生成器的 dumbbell 模板产生。
网格布局批次:Lyu 等 L3、L6 的网格与机器落位,机器挪到相邻格边中点(LyuL3E、LyuL6E),
以及同一张 4x4 网格上只差机器选位的 G(paper01,均匀散布,LC21)与 GU(中间一行左右两格各成一个加工单元,LCU21)。
沿主干接入的版本见 input/instances_spine_h0/、experiments_spine_h0/;
h=0.5 的旧版见 input/instances_legacy_dumbbell_h05/、experiments_legacy_dumbbell_h05/。

Regenerate the STRC instances under the layout rules and node model of the generator in engine/ (taken from pdcs_new).

    py -m tools.gen_instances
"""
from __future__ import annotations

import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from algorithm.clbs_bridge import (  # noqa: E402
    CLBS_INPUT,
    _generator,
    build_instance,
    make_pub_spec,
    make_spec,
)

OLD_INPUT = os.path.join(os.path.dirname(ROOT), "clbs", "input")
# 文件中写 c=2(沿用 paper01);STRC 加载时由 clbs_bridge 覆盖为 c=3,见 AGENTS.md。
# Files carry c=2 (paper01's setting); STRC overrides it to c=3 on load via clbs_bridge, see AGENTS.md.
NODE_MODEL = {"machine_capacity": 2, "headway": 0.0}

# 机器经各自的支线挂在枢纽上;同一枢纽上的两台机器画在主干上下两侧。
# Machines hang off the hubs on their own spurs; two machines on one hub are drawn above and below the trunk.
HAND_LAYOUTS = {
    "example_3x3x2": {
        "nodes": ["v0", "c1", "c2", "r1", "r2", "r3", "w0"],
        "corridors": [
            {"u": "v0", "v": "c1", "time": 2},
            {"u": "c1", "v": "r1", "time": 2},
            {"u": "c1", "v": "c2", "time": 3},
            {"u": "c2", "v": "r2", "time": 2},
            {"u": "c2", "v": "r3", "time": 2},
            {"u": "c2", "v": "w0", "time": 2},
        ],
    },
    "congested_8x4x4": {
        "nodes": ["v0", "c1", "c2", "r1", "r2", "r3", "r4", "w0"],
        "corridors": [
            {"u": "v0", "v": "c1", "time": 2},
            {"u": "c1", "v": "r1", "time": 2},
            {"u": "c1", "v": "r2", "time": 3},
            {"u": "c1", "v": "c2", "time": 6},
            {"u": "c2", "v": "r3", "time": 2},
            {"u": "c2", "v": "r4", "time": 3},
            {"u": "c2", "v": "w0", "time": 2},
        ],
    },
}

# 网格布局批次中取自 Lyu 等附录 A 的布局:每种网格取机器最多的一张(4x4 取 L3,5x5 取 L6)。
# Layouts taken from Lyu et al. Appendix A: the one with the most machines on each grid (L3 on 4x4, L6 on 5x5).
PUB_KEYS = ("LyuL3", "LyuL6")


def _write(data: dict, sub: str = "") -> str:
    folder = os.path.join(CLBS_INPUT, sub) if sub else CLBS_INPUT
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, data["name"] + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def hand_instance(name: str) -> dict:
    with open(os.path.join(OLD_INPUT, name + ".json"), encoding="utf-8") as f:
        old = json.load(f)
    data = copy.deepcopy(old)
    lay = HAND_LAYOUTS[name]
    data["network"] = {
        "lu_node": "v0",
        "out_node": "w0",
        "nodes": list(lay["nodes"]),
        "corridors": [dict(c) for c in lay["corridors"]],
        "node_model": dict(NODE_MODEL),
    }
    _generator.measure(data)
    return data


def generator_instances():
    out = []
    for tag in ("funnel", "high", "mid"):
        out.append(("ext", build_instance(make_spec(tag, 0.3, 0.6, 8, 4, 4, 3, 42,
                                                    layout="dumbbell"))))
    for k in range(5, 11):
        out.append(("ext", build_instance(make_spec("mid", 0.3, 0.6, 2 * k, k, k, 3, 42,
                                                    layout="dumbbell"))))
    for key in PUB_KEYS:
        out.append(("pub", build_instance(make_pub_spec(key, 0.3, 0.6, 8, 4, 3, 42,
                                                        grid_machine_on_edge=True))))
    for sites in ("spread", "cells"):
        out.append(("pub", build_instance(make_spec("scatter", 0.3, 0.6, 8, 8, 4, 3, 42,
                                                    checker_sites=sites))))
    return out


def main() -> None:
    for name in HAND_LAYOUTS:
        print("wrote", _write(hand_instance(name)))
    for sub, data in generator_instances():
        print("wrote", _write(data, sub))


if __name__ == "__main__":
    main()
