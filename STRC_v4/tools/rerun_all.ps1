# 按论文用到的顺序串行重跑全部实验(单进程,不并行),日志写入 experiments/_rerun_log.txt。
# Rerun every experiment used by the paper, serially (single process); log to experiments/_rerun_log.txt.
param([switch]$SkipConvergence)
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
$py = "C:\ProgramData\Anaconda3\python.exe"
$log = "experiments\_rerun_log.txt"
"start $(Get-Date)" | Set-Content $log
$cmds = @(
    "-m tools.sync_database",
    "-m tools.cheap_baselines",
    "-m tools.cheap_baselines --block-len 5 --out experiments/cheap_baselines_L5.csv",
    "-m tools.cheap_baselines --block-len 2 --out experiments/cheap_baselines_L2.csv",
    "-m tools.cheap_baselines --suite scale --out experiments/cheap_scale_full.csv",
    "-m tools.cheap_baselines --suite scale --block-len 5 --out experiments/cheap_scale_L5.csv",
    "-m tools.cheap_baselines --suite scale --block-len 2 --out experiments/cheap_scale_L2.csv",
    "-m tools.cheap_baselines --suite grid --out experiments/cheap_grid_full.csv",
    "-m tools.cheap_baselines --suite grid --block-len 5 --out experiments/cheap_grid_L5.csv",
    "-m tools.cheap_baselines --suite grid --block-len 2 --out experiments/cheap_grid_L2.csv",
    "-m tools.expand_batch",
    "-m tools.scale_curve",
    "-m tools.e4_structure",
    "-m tools.pub_batch",
    # 毫秒量级方法的耗时:重复五遍取逐行中位数,覆盖上面各表的耗时列(其余列须逐遍一致)
    "-m tools.repeat_timing --reps 5",
    "-m tools.edge_probe --full",
    "-m tools.seg_completion",
    "-m tools.weight_sweep",
    "-m tools.prebuild_timing",
    "-m tools.paper_numbers"
)
if (-not $SkipConvergence) {
    foreach ($s in 42, 7, 2024) {
        $cmds += "-m tools.gr_convergence --instance S20x10x10 --seed $s --out-dir experiments/gr_convergence/serial"
    }
}
# 读上面结果表的核对与统计脚本 / Checks and statistics that read the result tables above
$cmds += "-m tools.e1_miss", "-m tools.e3_boundary", "-m tools.a2_audit", "-m tools.audit_checks",
         "-m tools.e7_checks", "-m tools.e8_ratio_check", "-m tools.ra_interval",
         "-m tools.p17_e5_stats", "-m tools.v3_numbers", "-m tools.v4_tests"
foreach ($c in $cmds) {
    "=== py $c  $(Get-Date)" | Add-Content $log
    $name = ($c -replace '[^A-Za-z0-9]+', '_').Trim('_')
    & $py $c.Split(' ') *> "experiments\_rerun_$name.txt"
    "exit $LASTEXITCODE" | Add-Content $log
}
"done $(Get-Date)" | Add-Content $log
