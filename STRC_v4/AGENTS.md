# STRC_v4 须知 / Notes for STRC_v4

本目录供 paper04_CN_v4 使用，与 v3 所用的 `STRC_new` 分开；引擎副本在 `engine/`。
This directory serves paper04_CN_v4 and is kept apart from `STRC_new` (used by v3); the engine copy lives in `engine/`.

## 机器节点容量 c：实验实际取 3，不是 2 / Machine-node capacity c: experiments use 3, not 2

- `input/instances/**/*.json` 里的 `network.node_model.machine_capacity` 都是 `2`，引擎的默认值与注释也是 `2`：这些都沿用 paper01 的设定。
- 本仓库所有实验都经 `algorithm/clbs_bridge.py` 的 `load_instance` / `parse_instance` 加载，加载时把容量**覆盖为 3**；只有设置环境变量 `STRC_MACHINE_CAP=2`（或 `inf`）时才改用其他值。
- 判断某次运行用的容量时，看 `clbs_bridge.MACHINE_CAPACITY`，不要看实例文件。

- `network.node_model.machine_capacity` in `input/instances/**/*.json` is `2`, and so are the engine defaults and comments; these carry over paper01's setting.
- Every experiment here loads instances through `load_instance` / `parse_instance` in `algorithm/clbs_bridge.py`, which **overrides the capacity to 3**; only the environment variable `STRC_MACHINE_CAP=2` (or `inf`) selects another value.
- To tell which capacity a run used, read `clbs_bridge.MACHINE_CAPACITY`, not the instance file.

## 净空时距 h = 0 / Node headway h = 0

v4 的算例取 `headway = 0`（v3 为 0.5），论文 v4 已去掉 \(h\)。途经路口而不等待的车，其节点停留为空区间 \([\alpha,\alpha)\)，不占车位。
v4 instances use `headway = 0` (v3 used 0.5), and paper v4 drops \(h\). A vehicle passing a junction without waiting has an empty
node stay \([\alpha,\alpha)\) and takes no slot.

## 完工时间的小数 / Fractions in makespans

走廊通行时间与加工时间多为整数；网格批次的半段格边长 1.5，故其完工时间可为 xx.5。
少数其他小数来自决策时刻 \(t_{\mathrm{now}} = 0.35\,C_{\max}(\mathcal{S}^0)\)。论文表中的一位小数多为多个随机种子的均值。

Corridor travel times and processing times are mostly integers; half grid edges in the grid batch are 1.5 long, so those makespans
can be xx.5. The few other fractions come from the decision time \(t_{\mathrm{now}} = 0.35\,C_{\max}(\mathcal{S}^0)\).
One-decimal values in the paper's tables are mostly means over seeds.

## 重跑 / Rerun

`tools/rerun_all.ps1` 重跑全部实验与后处理；推断性检验与 Holm 校正由 `python -m tools.v4_tests` 打印。
`tools/rerun_all.ps1` reruns every experiment and post-processing step; `python -m tools.v4_tests` prints the inferential tests with Holm correction.
