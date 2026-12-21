# ToDoList（pdcs_new，原 clbs_new 节点排他模型改造）

最后更新：2026-12-11 12:40

## ⚠ v3 整批重跑（可断点续跑，2026-12-11 起）

**入口**（在 `pdcs_new/` 下；与 Cursor / 网络无关，关 IDE、断网都不会停）：

```powershell
cd c:\Users\analy\Desktop\AI_Folder\pdcs_new
.\run_rerun_v3.ps1                  # 脱机启动，从断点继续
.\run_rerun_v3.ps1 -Status          # 看进度与 PID
.\run_rerun_v3.ps1 -Stop            # 结束编排进程
py -3 -u -m tools.rerun_v3 status   # 只看各阶段分片完成数
```

- 状态：`output/rerun_v3/state.json`；分片：`output/rerun_v3/shards/`；总日志：`output/rerun_v3/orchestrator.log`
- 电脑休眠/重启后，再执行一次 `.\run_rerun_v3.ps1` 即可续跑（已完成分片会跳过）
- 每个阶段全部完成后会：合并到 `output/*.csv` → 出表/宏/图 → 在本文件勾选
- 阶段顺序（禁止并行）：`main → prune → diag → samegen → sens_c → sens_c_mid → sens_h → ls → lyu → converge`
- 口径：h=0、新布局 9 组；Lyu 取 mid 档（28 算例）；converge 为缩小版（S11/S21/G × 4 种子，stall=200）
- 预计合计约 80–110 小时（converge 视早停而定）

- [x] 脱机启动编排并跑完全部分阶段（2026-12-14 核对：10 阶段全部完成，各「算例 × 方法 × 种子」无缺无重，日志无报错）
- [x] 看数后的论文决定（2026-12-14）：
  - 路径规划内嵌评价下 PDCS-R→PDCS 相同运行时间 −1.52%（p=0.11，不显著）：摘要、贡献 (5)、§5.2 优势来源、§5.4、结论 (2)(3) 已如实改写为「无显著差异」；`\GainProbeLoopPre` 改由 `gen_tables_ladder_v3.py macro_prune` 生成（主批次 B1 对 prune「关」档跨批次配对，+8.85%，7 胜 52 负），新增 `\WinProbeLoopPre`、`\LoseProbeLoopPre`
  - 局部搜索：节点模型下关掉整个局部搜索 +0.42%（p=0.92），只关错峰算子 −1.18%（p=0.017）。决定**从论文中删去局部搜索消融小节**（原 `sec:pricing`），方法本身保留；`\MatrixCells`、`\GainCertMatrix`、`\GainStaggerMatrix` 已无引用
  - Lyu 衍生实例：**暂不写进论文**。结果留档：原样档争用 2.7%–7.0%、第二档 1.0%–7.4%（「加压」名不副实，争用反而更低）；两档 PDCS 相对 OL/TS/AE 均显著更好
- [x] 正文过时数字与论断已按新数据改完（2026-12-14，均走宏，未编译）：节点容量高估、Ms 开销、OL 早停区间、收敛图图注、布局争用排序与布局段、AGV 配比段与结论 (1) 例外（改为 0.5 对 OL）、异构度段、tab:sens 表注、数量级表述、路径调用削减句
- [x] 三张数据图按新数据核对并重画（2026-12-14）：开销图方法名 CLBS→PDCS、OL/TS 合并标签、早停注记改区间；收敛图注释移出曲线区；容量图平台灰带改为 c=4–10；容量图图注删去 AE、c=3 表述订正；图表环境内的脚本名/路径注释已删
- [x] 逻辑检查（2026-12-14）已改：AE 优势拆分（新宏 \GainAERule 等，AE→PDCS-R 23.51%）、对照点位于优势峰值的说明、局部搜索描述按代码订正（改派取关键链任意真实工序，错峰才用让行记录，OL/TS 中错峰不起作用）、种子极差句、「成倍」→「呈指数」、假设 5 补离场
- [ ] 逻辑检查未改（待定）：tab:sens 与 tab:main 同一行 Holm 标记不同需表注说明；柔性段「不改变优势」与单调收窄不符；「p 值均为校正后」需加「除另注明外」；开销规律「大体一致」偏宽；§5.1 搜索能力段结论；「S22 校正前即为更差」措辞；引言思路段重复句
- [ ] 序言注释 91–96、171–182 仍是旧轮次的历史说明，未清理
- [ ] 全部回填后逐条核对正文 `%% !!` 论述与手算的 26%–42%

## 补充口径：各方法跑到早停后比较 $C_{\max}$（不计时间代价）——脚本已支持，实验未跑，论文暂不引用（2026-12-10）

- **目的**：论文主口径是「相同运行时间」。另备一个口径：各方法各自跑到连续 400 代无改进（或 2000 代上限）为止，不设挂钟上限，再比较可实现的 $C_{\max}$，用来回答「不给时间限制时差距还在不在」。**先不写入论文。**
- **代码（已改，2026-12-10）**：
  - `tools/baseline_ladder.py` 新增 `--protocol budget|converge`，**缺省 `budget`**（与改动前完全相同）；另加 `--max-gen`（缺省 2000）、`--stall-gen`（缺省 400），两种口径都生效。
  - `converge` 时 `time_budget_sec=None`；CSV 固定带 `suite,case,cap,het,contention,arm,seed,makespan,runtime_sec,generations,stopped_by`，缺省文件名追加 `_converge`（主批次即 `output/baseline_ladder_converge.csv`），不覆盖主批次。B0宽松、B0+ 与 B0 共用一次搜索，记同一组耗时与代数。运行结束打印各档平均耗时、平均代数与「代数上限截断」次数。
  - `paper01_SCI/CAIE/tab/gen_tables_ladder_v3.py` 新增 `tab_converge()`：若 `pdcs_new/output/baseline_ladder_converge.csv` 存在，写出 `tab/v3/tab_converge.tex`（版式同 `tab_main`，表底另加「平均搜索耗时」「平均代数」「代数上限截断」三行），不存在则跳过；**不生成宏、不 `--apply`，正文不 `\input`**。`tab_main` 的输出不变（`tab_compare()` 只加了带缺省值的参数）。
  - 冒烟测试已过（S11、1 个种子、`--max-gen 3`，2026-12-10），测试输出已删除。
- **耗时警告**：冒烟测试中 PDCS 每代约 8–9 s（OL 每代 < 0.1 s）。即使最短的「400 代无改进」，单次 PDCS 也约 1 h；跑满 2000 代约 4–5 h。9 组 × 10 种子仅 PDCS 一档就可能需 90–400 h。跑之前先决定是否缩小：减少种子或实例（`--seeds`、`--only`）、调小 `--stall-gen`、或分档并行（`--arms`，各写不同 `--out` 后合并）。
- [x] 决定规模后运行，例如：`py -u -m tools.baseline_ladder --protocol converge --seeds 42,7,2024,13,1,8,99,123,777,31415`  ← 缩小版 converge 完成（3 布局×4 种子） @ 2026-12-14T07:57:37+08:00
- [x] 修复写出 bug（2026-12-14）：`baseline_ladder.py` 在 converge 口径下写完完整格式后又落入通用循环，把同一结果按旧格式（无表头）重复写了一遍。已改为 converge 时跳过通用循环；`output/baseline_ladder_converge.csv` 与 `rerun_v3/shards/converge/*.csv` 已删去重复块（144→72 行，重复块与正文块逐项相同），原文件备份在 `rerun_v3/backup_old/*.dupbug.*`；`tab/v3/tab_converge.tex` 重新生成后不变
- [x] 检查 `stopped_by`：72 次全部为 `stall`，无 `max_gen` 截断（2026-12-14）
- [ ] ~~检查 `stopped_by`~~：若有 `max_gen`，说明 2000 代仍截断了搜索，需加大 `--max-gen` 重跑或在表注说明
- [ ] 运行 `py -3 paper01_SCI/CAIE/tab/gen_tables_ladder_v3.py`（不加 `--apply`）生成 `tab/v3/tab_converge.tex`；是否写入论文另行决定

## ⚠ 布局改版（脊式机器沿主干接入、网格合并为 G）：代码已改，全部实验尚未重跑（2026-12-09）

- 论文 v3 图 `fig:layouts` 由五种路网改为四种：脊式 S11/S21/S22 + 网格 G；原网格 GC（`low`）删去，GD（`scatter`）改为新网格 G。机器一律经直支线接到走廊上的**接入路口**（容量 1，与普通路口相同），不再挂在枢纽或网格交点上。
- 代码改动：
  - `algorithm/generator.py`：新增 `_spine`（每个加工区为主干上间隔 `zone_step`=1 的接入路口 a1..a4 / b1..b4，机器经 2 的支线接入；两端通道接在区端，中段通道接在两区之间）与 `_checker`（4×4 网格，8 条内部格边在中点拆成 1.5+1.5，分点为接入路口，机器经 1 的支线接入；位置 `CHECKER_SITES_4x4`，其他规模用最远点采样 `_spread_edge_sites`）。预设 funnel/high/mid → `spine`，scatter → `checker`；旧拓扑保留在 `LEGACY_PRESETS` 与 `dumbbell/grid/mesh`，复现旧结果用 `make_spec(..., layout="dumbbell")` 等。新实例文件名为 `LS..`、`LC..`，与旧 `LD..`、`LM..` 不冲突。
  - `algorithm/network.py` `far_group_cut`：远端组取“不低于中位数”，近端组并入源侧（脊式布局近端区主干是单条走廊，只以 LU 为源会被卡成 1）。旧哑铃布局上取值不变（已核对 funnel/high/mid = 1/1/2）。
  - `tools/abc_matrix.py`：删去 `A low`，算例 10 → 9 组；`tools/prune_ablation.py` 默认格 `A low` → `A scatter`；`tools/samegen_summary.py` 删去 `A low`。
  - 单元测试 17/17 通过。
- 结构量（不依赖实验，已算出）：节点/走廊 S11 21/20、S21 23/24、S22 24/26、G 34/42；毛坯库到最远机器的无干扰行程 脊式 16、G 15.5（已写入 `\LegDumbbell`、`\LegGrid`，并改了正文“行程由 10 增至 20”的论述）。
- [x] 与 h=0 重跑**合并执行**：主批次、加速开关、开销诊断、同代数对照、敏感性（S11/S21）、收敛与案例分析全部要在新布局上重跑  ← ladder_diag 完成；收敛图与协议图已重画 @ 2026-12-12T01:21:31+08:00
- [x] v3 与 v2 的表、图已分开（2026-12-09）：v3 专用出表脚本 `tab/gen_tables_ladder_v3.py`（读 `pdcs_new/output`，写 `tab/v3/`，`--apply` 写回 `paper01_CN_v3.tex`；标签 scatter→G、删 low；表头措辞 两两比较 / 逐次相对差 / 合计(n 次比较)）；`pdcs_new/tools/sens_summary.py`、`samegen_summary.py` 改写到 `tab/v3/`；v3 正文 `\input` 改指 `tab/v3/`。v3 专用图 `fig/fig_layouts_v3_CN`、`fig_case_gantt_v3_CN`、`fig_case_chain_v3_CN`、`fig_convergence_v3_CN.py`（输出 `fig_convergence_closedloop_v3_CN`）。`tab/` 下共用表、`gen_tables_ladder.py` 与上述四张共用图已从 git 恢复为 v2 原样
- [x] v3 删去案例分析一节（2026-12-10）：甘特图 `fig_case_gantt_v3_CN`、关键链图 `fig_case_chain_v3_CN` 与 `\Case*` 宏不再使用，重跑后**无需**重画这两张图、无需跑 `--case-study`（脚本保留）
- [x] 收敛图重画（2026-12-10）：`fig/fig_convergence_v3_CN.py` 只画可实现 $C_{\max}$，删去 OL 代理目标虚线；OL/TS 标在早停时刻并以点线延伸；曲线自各种子都完成首代起绘制。正文删去术语「乐观幅度」。重跑后核对图注中的「约 20 s」「约 33 s」
- [ ] `tab/v3/` 中的表目前仍是旧布局数据，含 `GC`、`GD` 行；重跑后用 `gen_tables_ladder_v3.py` 重新生成即消失
- [x] v3 表格重组（2026-12-10）：原 `tab_main`（逐组 $C_{\max}$ + 合计对比 + 消融）、`tab_bytag`、`tab_prune` 三表合为两表——`tab_main`（与基线比较：逐组各行 + 表底合计块，Holm 族 = 三个基线对比）与 `tab_ablation`（上部五个合计消融对比，含相同代数一行；下部加速开关逐组；Holm 族 = 三个同运行时间消融，同代数与加速两行各为单次检验）。脚本函数 `tab_compare()`、`tab_ablation()`；现有 `tab/v3/` 两表是用 `LADDER_LEGACY_LABELS=1` 在旧 CSV 上生成的，数字与原表逐项一致
- [ ] `fig/_style.py` 第 131 行标签映射（low:GC、scatter:GD）与 v2 共用；重画 `fig_prediction3`、`fig_protocol`、`fig_sens_capacity` 前先做 v3 专用映射与 `_v3_CN` 输出名（同上，v3 正文引用一并改）
- [ ] 重新生成：`tab_instances`、`tab_main`、`tab_ablation`、`tab_sens`、`fig_prediction3`、收敛图、甘特图与案例链图；宏 `\Contention*`（`\ContentionALow` 已不再引用，可删）、`\GainLoop*`/`\GainProbe*`（`\GainLoopLow`、`\GainProbeLow` 已不再引用，可删）、`\Scn*`、`\Sens*`、`\SameGen*`、`\LBGap*`、`\CellsSig*` 等；`\NCases` 已改为 9
- [ ] 核对正文中带 `%% !!` 注释的句子：争用排序 S11 > S21 > S22 > G、“九组实例中取到最大的都是 LB_chain”、“派遣九组中六组为负”、四种布局上的降幅区间与派遣收益方向

## ⚠ 节点净空时距 h 改为 0：代码已改，全部实验尚未重跑（2026-12-09）

- 论文 v3 已删去净空时距 $h$（正文、公式、算法伪代码、参数表、框架图），模型按 $h=0$ 叙述。
- **现有全部结果都是在 $h=0.5$ 下得到的**：主批次、加速开关、开销诊断、同代数对照、$c$ 与 $H$ 敏感性、案例分析、收敛曲线等，包括 `clbs_new/output` 与本目录 `output/` 下的 CSV。论文中的数值宏、表、图目前仍来自这些旧结果，与正文模型不一致，须重跑后替换。
- 代码改动（机制本身保留，只改取值）：
  - `algorithm/instance.py`、`algorithm/generator.py` 中 `node_headway` 缺省值 0.5 → 0.0（受控算例在内存生成，因此也随之取 0）；
  - `tools/baseline_ladder.py` 新增 `--headway`，缺省 0，对全部算例集生效并覆盖算例文件中的值；非 0 时缺省输出文件名追加 `_h<值>`，复现旧结果用 `--headway 0.5`；
  - `tools/gen_lyu_derived.py` 加压档 h 0.5 → 0，`input/lyu/stress/` 的 57 个 JSON 已重新生成（只生成数据，未跑实验）；原样档本来就是 h=0。
- [x] 以 $h=0$ 重跑主批次：`py -u -m tools.baseline_ladder --seeds <10 个种子>`  ← 主批次完成并已 --apply 回填 @ 2026-12-11T21:45:19+08:00
- [x] 以 $h=0$ 重跑其余批次（加速开关、开销诊断、同代数对照、敏感性、收敛与案例分析等），这些脚本未加 `--headway` 参数，靠缺省值 0  ← samegen 完成并已写 samegen_macros.tex @ 2026-12-12T04:11:56+08:00
- [ ] 校验全部运行通过校验器，重新生成论文的表、图与数值宏
- [ ] 逐条核对正文中依赖具体数值的论述，例如显著组数、「加速前无净收益」、争用强度区间、各降幅

## ⚠ 改名说明：本目录代码尚未重新运行（2026-12-08）

- 本目录由 `clbs_new` 复制而来（未复制 `__pycache__`、`.pytest_cache`），`clbs_new` 原样保留。
- 方法改名：CLBS → **PDCS**（Per-vehicle Dispatch with Capacity-aware Safe-interval search，逐车规划派遣与容量感知安全区间搜索）；消融配置 CLBS-R → **PDCS-R**。
- 只改了代码注释、用法说明、命令行描述、README 与生成 LaTeX 时写入的注释路径（`clbs_new/` → `pdcs_new/`，`clbs/ 目录下` → `pdcs_new/ 目录下`）；算法逻辑、参数、内部配置编号（B0/B1/B2/BL 等）均未改动。
- `tools/_time_cmp.py` 中指向旧模型文件夹 `clbs` 的路径有意保留（该文件夹真实存在，用于新旧模型耗时对比）。
- **`output/`、`database/`、`input/` 下的 CSV、JSON、日志均是 `clbs_new` 改名前跑出的结果，未在本目录重跑。** 下文的历史记录也保留原名 CLBS、`clbs_new`，未改。
- [ ] 在本目录重跑主批次与所需对照，确认结果与 `clbs_new/output` 一致后，再以本目录为准
- [x] v3 出表脚本 `tab/gen_tables_ladder_v3.py` 已改读 `pdcs_new/output`（v2 的 `gen_tables_ladder.py` 仍读 `clbs_new/output`，不动）；公开基准 `gap_ideal.csv` 仍取自 `clbs_new`
- [x] 中文 v3 正文、中文图（框架、案例甘特、案例链、收敛）与中文表中的 CLBS / CLBS-R 已改为 PDCS / PDCS-R（2026-12-09）；这些改动现只在 v3 专用文件（`*_v3_CN`、`tab/v3/`）中，共用文件已恢复，v2 仍为 CLBS；英文版与 fig/_style.py 的英文图例未改

## ⚠ 新增 Lyu 2019 衍生算例集：已生成数据，实验尚未运行（2026-12-08）

**目的**：让论文中至少一组算例能说明「由哪个公开数据集衍生而来」。正文现有的 10 组受控算例全部由生成器自建，与公开数据集无衍生关系；Homayouni–Fontes 的 7 个运输矩阵全部不对称（其中 2 个违反三角不等式），还原不出双向走廊网络，所以不用它衍生。

**数据来源（只读）**
- Lyu 等 (2019) IEEE Access 7，doi:10.1109/ACCESS.2019.2919109，第二组测试实验（Table 6、Table 7、Figures 10–15）。
- 机读编码取自 van Os 配套工具集 `TUE-EE-ES/TJSP-toolset`，提交号 `db90a81258e5fa297980da32812eafeba43d3908`：
  - `database/raw/tjsp_toolset/data/benchmarks/lyu2019/jobs/`（14 个工件文件，2026-12-08 新下载）；
  - `.../lyu2019/layouts/`（6 张布局，原已在库，与 `PUB_LAYOUTS` 逐项核对一致）。
- 问题号与布局号的对应、各问题的车数取自同一工具集 `experimental-results/lyu2019-results-900-5/experiments/EX<问题><布局>-<车数>.data`，共 57 组（14 个问题 × 3–5 档车数，与 Lyu Table 6 相同）。
- 源文件笔误：`12.data` 首行写 7 台机器，但实际用到机器 8，且位于 `8machines/`、配 8 机布局 6（van Os 的 EX126-* 也原样沿用 7）。生成时以布局的机器数为准，首行值记入 `_source.header_machines`。

**生成脚本**：`py -m tools.gen_lyu_derived`（`--list` 只打印特征表）。输出 114 个算例：
- `input/lyu/raw/`（原样档，57 个）
  - 保留：工件、工序、可选机器、加工时间逐位取自 Lyu；布局拓扑取自 Lyu；车数取 Lyu 各档。
  - 补充：网格边 1 个时间单位（van Os 口径，原文未发表逐段时长）；机器与两库经 0.5 的支线挂到网格节点（假设 6）；节点容量 c=1（对应 Lyu 约束 (11)）；h=0；成品回运 δ_ret=1。
  - 实测：T̄t/T̄p 为 0.43–0.64，H 为 0.04–0.09，F 为 0.18–0.44。
- `input/lyu/stress/`（加压档，57 个）
  - 工件数据与布局同原样档，加工时间不缩放；只把全部走廊时长乘同一系数（6.2–9.3 倍，按 0.5 取整），使 T̄t/T̄p 为 3.85–4.08，与主实验的标定值 4.0 对齐；节点模型取主实验默认 c=2、h=0.5。
- 每个 JSON 的 `_source` 字段记有来源文件、提交号，以及保留了什么、补充了什么。
- 已做的检查：114 个文件全部能被 `parse_instance` 读入且路网连通；抽查 P14 工件 8 工序 3 与原文件逐位相同。**除此之外没有运行任何求解。**

**口径**：两档都**不可**与 Lyu 或 van Os 的参照值比较。边权、支线、节点容量与走廊整段互锁都与其模型不同，见 `database/README.md` 第八节。

**待跑实验（尚未运行）**
- [ ] 两档各 57 个算例，跑与主实验相同的配置（B0、B0+、B1、B2、BL，即 OL、TS、PDCS-R、PDCS、AE），种子数与预算同主批次。入口已就绪（2026-12-08 给 `tools/baseline_ladder.py` 加了 `--suite`，只改未跑）：
  - 只跑受控算例（与改动前完全相同，写 `output/baseline_ladder.csv`）：`py -u -m tools.baseline_ladder --budget 90 --seeds 42,7,2024,13,1,99,123,777,31415,8`
  - 只跑 Lyu 两档：在上式后加 `--suite lyu-raw,lyu-stress`
  - 受控 + 两档：加 `--suite controlled,lyu-raw,lyu-stress`
  - 子集：`--fleet mid`（每个问题只取 Lyu 车数中间一档，两档共 28 个）；`--only P14,A4-`（Lyu 算例按名字子串筛选）
  - 先加 `--dry-run` 核对选中的算例与预计耗时，不求解
  - 口径：Lyu 算例的 c 用文件自带值（原样档 1、加压档 2），只有显式 `--cap` 才覆盖；`--het` 只作用于受控算例；非单独 controlled 时 CSV 带 `suite` 列，缺省写 `output/baseline_ladder_<算例集>.csv`，不覆盖主批次
  - 耗时（`--dry-run` 估算，10 种子、90 s、4 次搜索）：受控 10 个约 10 小时；两档全部 114 个约 114 小时；`--fleet mid` 的 28 个约 28 小时（4 种子约 11 小时）
- [ ] 先跑 `price_matrix.instance_contention` 测两档的争用强度，判断原样档是否争用过弱、只适合作对照
- [ ] 全部结果过校验器；汇总相对 OL / TS 的增益与 Wilcoxon 检验，按档、按车数分组报告
- [x] 结果出来后再决定论文写法：在「算例」一节加一段「Lyu 衍生算例」并说明衍生关系（保留了什么、补充了什么），在实验部分加一张表  ← lyu mid 批次完成，见 output/baseline_ladder_lyu-raw+lyu-stress.csv @ 2026-12-14T03:42:10+08:00

---

## 论文中的新名称（代码、CSV、日志保留旧名）

- 方法：B0→OL，B0宽松→OL-RD，B0+→TS，BL→AE，B1→PDCS-R，B2→PDCS（中文 v3 已同步，2026-12-09）
- 布局：funnel→S11，high→S21，mid→S22，low→GC，scatter→GD
- 车臂比/车机比 → AGV 配比（$N_A/N_M$）
- 对照写在 `tools/baseline_ladder.py`、`algorithm/generator.py`、`paper01_SCI/CAIE/tab/gen_tables_ladder.py`、`fig/_style.py` 的注释里

## 待补跑实验（作者决定后统一跑；顺序执行，不要并行）

> 2026-11-08 15:00:第 1、2 条已跑完并写入论文 5.3 节(表 `tab:sens`,`tools/sens_summary.py --tex` 生成 `tab/tab_sens.tex` 与 `tab/sens_macros.tex`;数据 `output/sens_*.csv`)。第 3 条(同代数,`samegen_full*.csv`)与第 4 条(`prune_ablation.csv`,旧结果备份为 `prune_ablation_v1.csv`)运行中。

1. **[已完成] 机器节点容量 c 敏感性**（论文 5.3 节已留 `\TBD` 占位；§2.4 与参数表也声称"另行度量"）
   - 算例：S11（funnel）、S21（high），c ∈ {1, 2, ∞}（c=2 可复用主批次）
   - 方法：OL、TS、AE、CLBS（敏感性只比本文与对比方法，不跑 CLBS-R）
   - 10 种子、90 s；估计 2 算例 × 2 个新 c × 4 方法 × 10 种子，约 4–5 h
   - 需新写或扩展工具：`baseline_ladder` 增加 `--capacity` 参数，或新建 `tools/capacity_sens.py`
2. **[已完成] 异构度 H 在节点模型下重跑**（论文 5.3 节"异构度"段仍是旧模型 matrix 批次，带 `%% !!` 注释）
   - 在 S11 上取 H ∈ {0, 0.15, 0.3, 0.5}，比较 OL、TS、AE、CLBS，10 种子、90 s
3. **[已完成,同代数口径] 闭环内派遣的证据**（CLBS-R vs CLBS）：全部 10 组 × 10 种子各 30 代,CLBS −15.57%,97 胜 3 负,p<1e-4;逐组校正前 10/10 显著,Holm 后最小 p=0.058。汇总 `tools/samegen_summary.py --tex` → `tab/samegen_macros.tex`;论文 5.4、5.5、结论 (3)、局限 (2)、贡献与摘要已改写;旧图 `fig:protocols` 已删
   - **[已完成 2026-11-08]** 加速后的解码器在 90 s 同挂钟下重跑 CLBS-R/CLBS(3 进程并行,`output/ladder_b12_g*.csv`),经 `tools/merge_b12.py` 并入 `baseline_ladder.csv`(原文件备份为 `baseline_ladder_v1.csv`)。结果:CLBS-R→CLBS −2.69%(64/34,p=0.0015,HL −3.30% [−5.50,−0.90]),由加速前的 +2.07%(不显著)翻为显著;OL→CLBS −22.21%、TS→CLBS −15.01%、AE→CLBS −29.14%。表、宏、`fig_prediction3` 已重生成,正文派遣叙事已按"开环与闭环内均显著、闭环内净收益受开销所限"改写
   - 原三选一
   - 同代数批次正式化（`tools/samegen_check.py` 扩到 10 算例 × 10 种子）
   - 或用加速后的解码器在 90 s 下重跑 CLBS-R/CLBS
   - 或 180 s 预算重跑 CLBS-R/CLBS
4. **[已完成] 降本对照重跑**(−6.48%,44/0;加速 2.30×;已回填 `tab_prune` 与宏。开销诊断 `ladder_diag` 已用新解码器重跑:`\CostMultAfter` 4.54、`\CostMultBefore` 10.4,`\MsOpen/\MsLoopRule/\MsLoopProbe` 手工更新为 0.74/18.5/83.9 ms;收敛图、开销图、案例图已重画;案例算例两档 C_max 不变(91.0/54.5)。旧结果备份为 `*_v1`)（解码器已改为按下界升序试探，`tab_prune`、`\RouteCallCut*`、§4.4.4 的扫描顺序描述需更新）
5. **其余旧模型批次**：附加代价扫描（θ，节点模型下暂不支持定价）——[中文 v3 已从论文中删去，无需重跑]、同代数口径图 `fig_protocols`、动机算例图 `fig_motivating`；重跑或从论文中删去
   - 公开基准无需重跑：删去争用约束后与模型改造无关

## 当前进度（执行到哪里了）

- [x] 代码改造完成（`clbs` 原样保留，所有改动都在 `clbs_new`）
  - 毛坯库 `v0` 与成品库 `w0` 分开，成品库在路网对端，两库不排他
  - 机器节点容量 c（默认 2，`None` 表示 ∞），含交接车；交接时间 0；节点间隔 h = 0.5
  - 空车停在机器待命位并计入 c；机器满时把最早停放的空车驱离到最近库区（每个任务最多 2 次）
  - 路口容量 1，路由改为安全区间搜索（SIPP）
  - 网格类布局：机器挂在短支线上
  - 校验器新增节点容量、首末库区检查；测试新增 T16
- [x] 自测：16/16 测试通过；`node_smoke` 全部 PASS（各布局 × c∈{1,2,3,∞} × rule/exact）
- [x] 论文 A–D 已改完（`paper01_SCI/CAIE/paper01_CN_v2.tex`），可正常编译（32 页，无错误）
- [x] 新增 Lyu 式对照档 BL（AGV 编入染色体，`dispatch="gene"`），已接入 `tools/baseline_ladder.py`；测试 17/17 通过（新增 T17）
- [x] 论文改为以 C_max 为唯一判定指标（摘要、引言、贡献、相关工作小结与对照表、实验问题与方案表、对比方法、结果、结论）；BL 的数字用占位宏 `\GainLyu` 等，显示为"[待重跑]"
- [x] 单种子 90 s 试跑（A high，seed 42）：B0 82.5 / B0+ 71.5 / B1 49.0 / B2 57.5 / BL 80.0，日志在 `output/_probe90_high.log`
- [x] 用户已确认重跑（2026-11-07 23:10）
- [x] 三项重跑完成（2026-11-08，并行，各单线程）：主批次 8.7 h、降本对照 3.3 h、诊断 0.5 h；全部运行过校验器
  - 主批次 → `output/baseline_ladder.csv`（日志 `run_main.log`）
  - 降本对照 → `output/prune_ablation.csv`（日志 `run_prune.log`）
  - 诊断 → `output/ladder_cost.csv`、`ladder_convergence.csv`、`case_study/`（日志 `run_diag.log`）
- [x] 表格与宏生成脚本已重建：`paper01_SCI/CAIE/tab/gen_tables_ladder.py`（读 `clbs_new/output`，含 BL 列，`--apply` 写回导言区宏；输出日志 `output/gen_tables.log`）
- [x] 已回填：`tab_main`、`tab_bytag`、`tab_prune`、`tab_instances`、71 个宏；重画 `fig_prediction3`、`fig_protocol`、`fig_convergence_closedloop`、`fig_case_gantt`、`fig_case_chain`（`fig/_style.py` 的 OUTPUT 已指向 `clbs_new/output`）；正文按实测改写；编译通过
- [ ] **← 当前：等作者决定 B1/B2 的定位**（见下方提醒第一条）

### 主批次结果（节点模型，10 算例 × 10 种子，90 s）

- B2 对 B0 −16.79%（93/6）、对 B0+ −9.12%（79/21）、对 BL −24.22%（98/2），均 p<1e-4
- 闭环 B0→B1 −18.12%，10/10 组显著；但不再随争用上升（布局族各组 −19%～−22%）
- 派遣：开环 B0→B0+ −8.04%（显著）；闭环内 B1→B2 **+2.07%，p=0.19，不显著**；全体均值 B1 69.79 < B2 70.67
- 降本：开启剪枝+复用使 B2 再降 4.74%（38/0）；B2 单次评价仍约为 B1 的 8 倍（旧模型约 5 倍）

## 自查命令（约 1–2 分钟）

```powershell
cd c:\Users\analy\Desktop\AI_Folder\clbs_new
$env:PYTHONIOENCODING="utf-8"
py -3 -m tests.test_all
py -3 -m tools.node_smoke
```

- `tests.test_all`：运行 16 项测试，应全部通过
- `tools.node_smoke`：各布局 × c∈{1,2,3,∞} × 两种派车方式解码并校验，应输出 `ALL PASS`

## 已完成的重跑（2026-11-08，记录命令以备复现）

1. 主批次（已含 BL 档）：`py -3 -u -m tools.baseline_ladder --budget 90 --seeds 42,7,2024,13,1,8,99,123,777,31415`（与旧批次 `clbs/output/baseline_ladder.csv` 同一组种子）（每个算例每个种子约 5 分钟，10 算例 × 10 种子约 8–9 小时）
2. 降本对照：`py -3 -u -m tools.prune_ablation`
3. 诊断：`py -3 -u -m tools.ladder_diag`

## 提醒

- **解释器**：用 `py -3`（`python` 不在 PATH 上）；运行前先设 `$env:PYTHONIOENCODING="utf-8"`。
- **解码变慢约 5 倍**（如 rule 派车 6.7 ms → 41 ms），90 s 预算不变时 GA 代数减少；makespan 也变长（`high` exact 155 → 179）。
- **定价（θ>0）在节点模型下不支持**，会报 `ValueError`；论文局限（4）已注明。论文中的定价结果、局部搜索消融仍是旧模型结果。
- **论文中所有数值需在重跑后重新生成**：算例表 `tab_instances`、主结果表、`\LegDumbbell`、`\Contention*`、`\LBGap*`、案例分析。
- **动机算例图 `fig_motivating`** 仍按旧模型计算（文中已注明两库重合），必要时重画。
- **相关工作表 `tab:related`** 中 sun2023、kim2026、li2026 的"节点排他"列标了 `ref_check`，需对照原文核实。
- 旧模型结果保留在 `clbs/output`，不要覆盖。
- **闭环内派遣不显著（已证实）**：正文已改为"派遣只在开环下显著、闭环内被开销抵消"，并在 5.4 节留了 `%% !!` 注释。待作者决定：B2 是否仍作"本文方法"，还是改以 B1 为主方法、或缩短派遣开销后重跑；贡献 (2) 与第 4 章对派遣的定位相应调整。
- **独立算例批次（matrix，16 组）、附加代价扫描、同代数口径（fig_protocols）、公开基准**仍是旧模型结果，正文已注明或未改动，必要时在节点模型下重跑。
- **c 敏感性实验**：已列入"待补跑实验"第 1 条。
- **第 5 章结构（2026-11-08）**：5.1 实验设置与对比方法（含公开基准）→ 5.2 与对比方法的比较 → 5.3 敏感性分析（CLBS 对 OL/TS/AE 逐组）→ 5.4 消融（含各组成部分在不同场景下的作用）→ 5.5 案例分析。`tab_bytag` 现为 CLBS 对三种对比方法的逐组表，逐组消融效应见 `fig_prediction3`。
- **v3 节点模型对比的手算数（2026-12-10）**：摘要、第 5.2 节「机器节点容量」与结论 (4) 中「$c=1$ 相对 $c=2$ 的 $C_{\max}$ 偏高约 26%–42%」由 `tab/v3/tab_sens.tex` 的 PDCS 列手算（S11 82.10/57.70、S21 70.15/55.65），重跑后核对或改为宏。

- [x] prune_ablation 完成并已回填（2026-12-12T00:52:07+08:00）

- [x] 阶段 sens_c 数据已合并，回填延后（2026-12-12T06:25:36+08:00）

- [x] 阶段 sens_c_mid 数据已合并，回填延后（2026-12-12T15:18:37+08:00）

- [x] c 与 H 敏感性完成并已回填 tab_sens（2026-12-12T16:59:17+08:00）

- [x] 节点模型下 LS 消融已跑完，见 tab/v3/ls_ablation_note.tex（2026-12-12T21:31:55+08:00）

- [x] 论文改在 `paper01_CN_v4.tex`（v3 原样保留）；出表脚本改名为 `tab/gen_tables_ladder_v4.py`，`--apply` 默认写回 v4；`tools/rerun_v3.py` 的调用与回填路径同步改为 v4（2026-12-15）

- [ ] 异构度 \=0\$ 处优势变小的解释待验证（2026-12-17）：v4 第 5.3 节「异构度」写入一种推测——中等 \\$ 下 OL/TS 把工件集中派给较快机器、通往其的走廊更易拥堵，\=0\$ 时基线指派本就分散。验证方法：在 sens_H 各组上统计 OL/TS 与 PDCS 派往最快机器的工序比例及其走廊等待时间；若不成立，改写或删去该推测。
