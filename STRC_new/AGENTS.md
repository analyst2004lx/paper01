# STRC_new 须知 / Notes for STRC_new

## 机器节点容量 c：实验实际取 3，不是 2 / Machine-node capacity c: experiments use 3, not 2

- `input/instances/**/*.json` 里的 `network.node_model.machine_capacity` 都是 `2`，`clbs_new` 的默认值与注释也是 `2`：这些都沿用 paper01 的设定。
- 本仓库所有实验都经 `algorithm/clbs_bridge.py` 的 `load_instance` / `parse_instance` 加载，加载时把容量**覆盖为 3**；只有设置环境变量 `STRC_MACHINE_CAP=2`（或 `inf`）时才改用其他值。
- `experiments/` 是 c=3 的结果，paper04 正文的全部数字取自这里（例如 E6 中 STRC 可行 50/50、耗时中位数 7.67 ms）；`experiments_c2/` 是 c=2 的复现（STRC 可行 49/50），不进入论文。
- 判断某次运行用的容量时，看 `clbs_bridge.MACHINE_CAPACITY`，不要看实例文件。

- `network.node_model.machine_capacity` in `input/instances/**/*.json` is `2`, and so are the defaults and comments in `clbs_new`; these carry over paper01's setting.
- Every experiment here loads instances through `load_instance` / `parse_instance` in `algorithm/clbs_bridge.py`, which **overrides the capacity to 3**; only the environment variable `STRC_MACHINE_CAP=2` (or `inf`) selects another value.
- `experiments/` holds the c=3 results, and every number in the paper04 text comes from there (e.g. E6: STRC feasible 50/50, median 7.67 ms); `experiments_c2/` is a c=2 reproduction (STRC feasible 49/50) that does not enter the paper.
- To tell which capacity a run used, read `clbs_bridge.MACHINE_CAPACITY`, not the instance file.

## 完工时间为何是 0.5 的倍数 / Why makespans are multiples of 0.5

走廊通行时间与加工时间都是整数；节点净空时距 `headway = 0.5`（论文中的 \(h\)）使单次运行的完工时间为整数或 xx.5。
少数其他小数来自决策时刻 \(t_{\mathrm{now}} = 0.35\,C_{\max}(\mathcal{S}^0)\)。论文表中的一位小数多为多个随机种子的均值。

Corridor travel times and processing times are integers; the node clearance headway `headway = 0.5` (\(h\) in the paper)
makes single-run makespans integers or xx.5. The few other fractions come from the decision time
\(t_{\mathrm{now}} = 0.35\,C_{\max}(\mathcal{S}^0)\). One-decimal values in the paper's tables are mostly means over seeds.
