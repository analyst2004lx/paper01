# ToDoList（pdcs_new，原 clbs_new 节点排他模型改造）

最后更新：2026-12-08 16:10

## ⚠ 改名说明：本目录代码尚未重新运行（2026-12-08）

- 本目录由 `clbs_new` 复制而来（未复制 `__pycache__`、`.pytest_cache`），`clbs_new` 原样保留。
- 方法改名：CLBS → **PDCS**（Per-vehicle Dispatch with Capacity-aware Safe-interval search，逐车规划派遣与容量感知安全区间搜索）；消融配置 CLBS-R → **PDCS-R**。
- 只改了代码注释、用法说明、命令行描述、README 与生成 LaTeX 时写入的注释路径（`clbs_new/` → `pdcs_new/`，`clbs/ 目录下` → `pdcs_new/ 目录下`）；算法逻辑、参数、内部配置编号（B0/B1/B2/BL 等）均未改动。
- `tools/_time_cmp.py` 中指向旧模型文件夹 `clbs` 的路径有意保留（该文件夹真实存在，用于新旧模型耗时对比）。
- **`output/`、`database/`、`input/` 下的 CSV、JSON、日志均是 `clbs_new` 改名前跑出的结果，未在本目录重跑。** 下文的历史记录也保留原名 CLBS、`clbs_new`，未改。
- [ ] 在本目录重跑主批次与所需对照，确认结果与 `clbs_new/output` 一致后，再以本目录为准
- [ ] `paper01_SCI/CAIE/tab/gen_tables_ladder.py` 等论文侧脚本仍读取 `clbs_new/output`，重跑后改为读取 `pdcs_new/output`
- [ ] 论文正文、图、表中的 CLBS / CLBS-R 尚未改为 PDCS / PDCS-R（作者决定稍后统一改）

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
- [ ] 结果出来后再决定论文写法：在「算例」一节加一段「Lyu 衍生算例」并说明衍生关系（保留了什么、补充了什么），在实验部分加一张表

---

## 论文中的新名称（代码、CSV、日志保留旧名）

- 方法：B0→OL，B0宽松→OL-RD，B0+→TS，BL→AE，B1→PDCS-R，B2→PDCS（论文现稿仍写 CLBS-R / CLBS，待同步）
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
5. **其余旧模型批次**：附加代价扫描（θ，节点模型下暂不支持定价）、同代数口径图 `fig_protocols`、动机算例图 `fig_motivating`；重跑或从论文中删去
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
