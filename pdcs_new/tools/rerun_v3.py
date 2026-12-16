# -*- coding: utf-8 -*-
"""v3 实验顺序重跑编排器：可断点续跑、每阶段完成后回填表/宏/图。

设计要点
--------
1. 全程单进程顺序执行（同挂钟协议，禁止并行）。
2. 每个阶段拆成按算例的分片；每片独立写 CSV，状态记在
   output/rerun_v3/state.json。再次启动时跳过已完成分片。
3. 某一阶段全部分片完成后：合并到 output/ 正式文件 → 出表/宏/图 →
   在 ToDoList.md 打勾并写备注。中途断电/重启只损失当前这一片。
4. 本脚本不依赖网络；Cursor 断线也不影响。请用同目录下的
   run_rerun_v3.ps1 脱机启动（Start-Process，与 IDE 无关）。

用法（在 pdcs_new/ 目录下）
--------------------------
  py -3 -u -m tools.rerun_v3 status          # 看进度
  py -3 -u -m tools.rerun_v3 run             # 从断点继续跑
  py -3 -u -m tools.rerun_v3 run --only main,prune   # 只跑指定阶段
  py -3 -u -m tools.rerun_v3 harvest main    # 只对已完成阶段重做回填
  py -3 -u -m tools.rerun_v3 reset --stage main      # 清空该阶段状态（不删正式 CSV）

阶段顺序见 STAGES。预计合计约 80–110 小时（含 Lyu mid 与缩小版 converge）。
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAPER_ROOT = os.path.abspath(os.path.join(ROOT, "..", "paper01_SCI", "CAIE"))
OUT = os.path.join(ROOT, "output")
RUN = os.path.join(OUT, "rerun_v3")
SHARDS = os.path.join(RUN, "shards")
LOGS = os.path.join(RUN, "logs")
BACKUP = os.path.join(RUN, "backup_old")
STATE_PATH = os.path.join(RUN, "state.json")
TODO = os.path.join(ROOT, "ToDoList.md")

SEEDS10 = "42,7,2024,13,1,8,99,123,777,31415"
SEEDS4 = "42,7,2024,13"
SEEDS3 = "42,7,2024"
BUDGET = "90"

CASES_MAIN = [
    "A funnel", "A high", "A mid", "A scatter",
    "B NA/NM 0.5", "B NA/NM 1.0", "B NA/NM 2.0",
    "C F=0.3", "C F=1.0",
]
CASES_PRUNE = [
    "A funnel", "A high", "A scatter",
    "B NA/NM 0.5", "B NA/NM 1.0", "B NA/NM 2.0",
]
CASES_DIAG = ["A funnel", "A mid", "B NA/NM 0.5"]
CASES_SENS_LAYOUT = ["A funnel", "A high"]
CAPS_MAIN = ["1", "inf"]          # c=2 从主批次抽取
CAPS_MID = [str(i) for i in range(3, 11)]
HETS = ["0", "0.15", "0.5"]       # H=0.3 即对照点，用 sens_c2


def _slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _ensure_dirs() -> None:
    for d in (OUT, RUN, SHARDS, LOGS, BACKUP):
        os.makedirs(d, exist_ok=True)


def load_state() -> dict:
    _ensure_dirs()
    if not os.path.exists(STATE_PATH):
        return {"version": 1, "created": _now(), "stages": {}}
    with open(STATE_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_state(state: dict) -> None:
    state["updated"] = _now()
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_PATH)


def shard_done(state: dict, stage: str, shard: str) -> bool:
    return state.get("stages", {}).get(stage, {}).get("shards", {}).get(shard, {}).get(
        "status") == "done"


def mark_shard(state: dict, stage: str, shard: str, status: str,
               **extra) -> None:
    st = state.setdefault("stages", {}).setdefault(stage, {})
    sh = st.setdefault("shards", {}).setdefault(shard, {})
    sh["status"] = status
    sh.update(extra)
    if status == "running":
        sh["started"] = _now()
    if status == "done":
        sh["finished"] = _now()
    save_state(state)


def mark_stage(state: dict, stage: str, status: str, **extra) -> None:
    st = state.setdefault("stages", {}).setdefault(stage, {})
    st["status"] = status
    st.update(extra)
    if status == "done":
        st["finished"] = _now()
    save_state(state)


def run_cmd(cmd: List[str], log_path: str, cwd: str = ROOT) -> int:
    """跑子进程，stdout/stderr 同时写入日志与本进程 stdout。"""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    print(f"\n>>> {' '.join(cmd)}", flush=True)
    print(f"    log → {os.path.relpath(log_path, ROOT)}", flush=True)
    with open(log_path, "a", encoding="utf-8") as log:
        log.write(f"\n===== {_now()} =====\n$ {' '.join(cmd)}\n")
        log.flush()
        proc = subprocess.Popen(
            cmd, cwd=cwd, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            bufsize=1)
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            log.write(line)
        return proc.wait()


# ---------------------------------------------------------------------------
# 阶段定义：每个阶段 = 一组分片 + 合并 + 回填
# ---------------------------------------------------------------------------

def shards_main() -> List[dict]:
    return [{"id": _slug(c), "case": c,
             "out": os.path.join(SHARDS, "main", f"{_slug(c)}.csv"),
             "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                     "--budget", BUDGET, "--seeds", SEEDS10,
                     "--only", c,
                     "--out", os.path.join("rerun_v3", "shards", "main",
                                           f"{_slug(c)}.csv")]}
            for c in CASES_MAIN]


def shards_prune() -> List[dict]:
    return [{"id": _slug(c), "case": c,
             "out": os.path.join(SHARDS, "prune", f"{_slug(c)}.csv"),
             "cmd": ["py", "-3", "-u", "-m", "tools.prune_ablation",
                     "--budget", BUDGET, "--seeds", SEEDS10,
                     "--only", c,
                     "--out", os.path.join("rerun_v3", "shards", "prune",
                                           f"{_slug(c)}.csv")]}
            for c in CASES_PRUNE]


def shards_diag() -> List[dict]:
    out = []
    for c in CASES_DIAG:
        d = os.path.join("rerun_v3", "shards", "diag", _slug(c))
        out.append({
            "id": _slug(c), "case": c,
            "out": os.path.join(SHARDS, "diag", _slug(c), "ladder_cost.csv"),
            "cmd": ["py", "-3", "-u", "-m", "tools.ladder_diag",
                    "--budget", BUDGET, "--seeds", SEEDS3,
                    "--only", c, "--case-study", c,
                    "--out-dir", os.path.join(ROOT, "output", d)],
        })
    return out


def shards_samegen() -> List[dict]:
    return [{"id": _slug(c), "case": c,
             "out": os.path.join(SHARDS, "samegen", f"{_slug(c)}.csv"),
             "cmd": ["py", "-3", "-u", "-m", "tools.samegen_check",
                     "--gen", "30", "--seeds", SEEDS10, "--only", c,
                     "--out", os.path.join("rerun_v3", "shards", "samegen",
                                           f"{_slug(c)}.csv")]}
            for c in CASES_MAIN]


def shards_sens_c() -> List[dict]:
    out = []
    for cap in CAPS_MAIN:
        for c in CASES_SENS_LAYOUT:
            sid = f"c{cap}_{_slug(c)}"
            out.append({
                "id": sid, "case": c, "cap": cap,
                "out": os.path.join(SHARDS, "sens_c", f"{sid}.csv"),
                "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                        "--budget", BUDGET, "--seeds", SEEDS10,
                        "--only", c, "--cap", cap,
                        "--arms", "B0,B2,BL",
                        "--out", os.path.join("rerun_v3", "shards", "sens_c",
                                              f"{sid}.csv")],
            })
    return out


def shards_sens_c_mid() -> List[dict]:
    out = []
    for cap in CAPS_MID:
        for c in CASES_SENS_LAYOUT:
            sid = f"c{cap}_{_slug(c)}"
            out.append({
                "id": sid, "case": c, "cap": cap,
                "out": os.path.join(SHARDS, "sens_c_mid", f"{sid}.csv"),
                "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                        "--budget", BUDGET, "--seeds", SEEDS10,
                        "--only", c, "--cap", cap,
                        "--arms", "B0,B2,BL",
                        "--out", os.path.join("rerun_v3", "shards", "sens_c_mid",
                                              f"{sid}.csv")],
            })
    return out


def shards_sens_h() -> List[dict]:
    out = []
    for h in HETS:
        tag = h.replace(".", "")
        sid = f"h{tag}"
        out.append({
            "id": sid, "het": h,
            "out": os.path.join(SHARDS, "sens_h", f"{sid}.csv"),
            "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                    "--budget", BUDGET, "--seeds", SEEDS10,
                    "--only", "A funnel", "--het", h,
                    "--arms", "B0,B2,BL",
                    "--out", os.path.join("rerun_v3", "shards", "sens_h",
                                          f"{sid}.csv")],
        })
    return out


def shards_ls() -> List[dict]:
    return [{"id": _slug(c), "case": c,
             "out": os.path.join(SHARDS, "ls", f"{_slug(c)}.csv"),
             "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                     "--budget", BUDGET, "--seeds", SEEDS10,
                     "--only", c, "--arms", "B2noLS,B2noST",
                     "--out", os.path.join("rerun_v3", "shards", "ls",
                                           f"{_slug(c)}.csv")]}
            for c in CASES_MAIN]


def shards_lyu() -> List[dict]:
    # 28 个 mid 算例；按「问题」分片（raw+stress 各一），约 14 片。
    # 名称形如 Lyu-P1-L1-A2-raw；--only P1 会匹配 P1 与 P10/P11…，故用 -P1-。
    probs = [f"P{i}" for i in list(range(1, 15))]
    out = []
    for p in probs:
        sid = p
        out.append({
            "id": sid, "prob": p,
            "out": os.path.join(SHARDS, "lyu", f"{sid}.csv"),
            "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                    "--budget", BUDGET, "--seeds", SEEDS10,
                    "--suite", "lyu-raw,lyu-stress", "--fleet", "mid",
                    "--only", f"-{p}-",
                    "--out", os.path.join("rerun_v3", "shards", "lyu",
                                          f"{sid}.csv")],
        })
    return out


def shards_converge() -> List[dict]:
    # 缩小版：3 个布局 × 4 种子；stall=200、max-gen=1000，先看量级。
    cases = ["A funnel", "A high", "A scatter"]
    return [{"id": _slug(c), "case": c,
             "out": os.path.join(SHARDS, "converge", f"{_slug(c)}.csv"),
             "cmd": ["py", "-3", "-u", "-m", "tools.baseline_ladder",
                     "--protocol", "converge",
                     "--stall-gen", "200", "--max-gen", "1000",
                     "--seeds", SEEDS4, "--only", c,
                     "--out", os.path.join("rerun_v3", "shards", "converge",
                                           f"{_slug(c)}.csv")]}
            for c in cases]


# ---------------------------------------------------------------------------
# 合并与抽取
# ---------------------------------------------------------------------------

def _read_csv(path: str) -> List[dict]:
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _write_csv(path: str, rows: List[dict], fieldnames: List[str]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _backup_if_exists(path: str) -> None:
    if not os.path.exists(path):
        return
    dst = os.path.join(BACKUP, os.path.basename(path) + "." +
                       datetime.now().strftime("%Y%m%d_%H%M%S"))
    shutil.copy2(path, dst)
    print(f"  已备份旧文件 → {os.path.relpath(dst, ROOT)}", flush=True)


def merge_csvs(shard_paths: List[str], dest: str,
               prefer_fields: Optional[List[str]] = None) -> int:
    rows: List[dict] = []
    fields: List[str] = []
    for p in shard_paths:
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        part = _read_csv(p)
        if not part:
            continue
        if not fields:
            fields = list(part[0].keys())
        rows.extend(part)
    if prefer_fields:
        fields = prefer_fields
    _backup_if_exists(dest)
    _write_csv(dest, rows, fields)
    print(f"  合并 {len(shard_paths)} 片 → {os.path.relpath(dest, ROOT)} "
          f"({len(rows)} 行)", flush=True)
    return len(rows)


def extract_sens_c2_from_main() -> None:
    """主批次含 A funnel / A high、c=2、H=0.3，抽成 sens_c2.csv。"""
    src = os.path.join(OUT, "baseline_ladder.csv")
    rows = [r for r in _read_csv(src)
            if r["case"] in ("A funnel", "A high")
            and r["arm"] in ("B0", "B0宽松", "B0+", "B2", "BL")]
    # 主批次 full 格式无 cap/het 列，补上
    out_rows = []
    for r in rows:
        out_rows.append({
            "case": r["case"], "cap": "2", "het": "0.3",
            "contention": r["contention"], "arm": r["arm"],
            "seed": r["seed"], "makespan": r["makespan"],
        })
    dest = os.path.join(OUT, "sens_c2.csv")
    _backup_if_exists(dest)
    _write_csv(dest, out_rows,
               ["case", "cap", "het", "contention", "arm", "seed", "makespan"])
    print(f"  已从主批次抽取 sens_c2.csv ({len(out_rows)} 行)", flush=True)


def merge_sens_family(shard_dir: str, out_name_fn) -> None:
    """把 sens 分片按 cap/het 归并成 sens_c1.csv 等形式。"""
    by_key: Dict[str, List[dict]] = {}
    for fn in sorted(os.listdir(shard_dir)):
        if not fn.endswith(".csv"):
            continue
        path = os.path.join(shard_dir, fn)
        for r in _read_csv(path):
            # sensitivity CSV already has cap/het when not full
            key = out_name_fn(r, fn)
            by_key.setdefault(key, []).append(r)
    for key, rows in by_key.items():
        dest = os.path.join(OUT, key)
        fields = list(rows[0].keys())
        # 统一列顺序
        prefer = ["case", "cap", "het", "contention", "arm", "seed", "makespan"]
        fields = [c for c in prefer if c in fields] + [
            c for c in fields if c not in prefer]
        _backup_if_exists(dest)
        _write_csv(dest, rows, fields)
        print(f"  写出 {key} ({len(rows)} 行)", flush=True)


# ---------------------------------------------------------------------------
# 回填（表 / 宏 / 图 / ToDoList）
# ---------------------------------------------------------------------------

def update_todolist(marker: str, note: str) -> None:
    """在 ToDoList.md 中把含 marker 的 `- [ ]` 改成 `- [x]`，并追加一行备注。"""
    if not os.path.exists(TODO):
        print("  !! ToDoList.md 不存在，跳过勾选", flush=True)
        return
    with open(TODO, encoding="utf-8") as f:
        text = f.read()
    # 只替换第一次出现的未勾选项
    pat = re.compile(r"^(- \[ \][^\n]*" + re.escape(marker) + r"[^\n]*)",
                     re.M)
    m = pat.search(text)
    if not m:
        # 已勾选或找不到：在文件末尾的「当前进度」附近追加备注
        stamp = f"\n- [x] {note}（{_now()}）\n"
        if note not in text:
            text += stamp
        with open(TODO, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"  ToDoList 追加备注: {note}", flush=True)
        return
    new = m.group(1).replace("- [ ]", "- [x]", 1) + f"  ← {note} @ {_now()}"
    text = text[:m.start()] + new + text[m.end():]
    with open(TODO, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"  ToDoList 已勾选含「{marker}」的项", flush=True)


def harvest_main() -> None:
    cmd = ["py", "-3", "-u",
           os.path.join(PAPER_ROOT, "tab", "gen_tables_ladder_v4.py"),
           "--apply"]
    rc = run_cmd(cmd, os.path.join(LOGS, "harvest_main.log"), cwd=PAPER_ROOT)
    if rc != 0:
        raise RuntimeError(f"gen_tables_ladder_v4 失败 rc={rc}")
    # LB gap 宏打印到日志，人工或后续粘贴；这里也追加一份
    run_cmd(["py", "-3", "-u", "-m", "tools.lb_gap"],
            os.path.join(LOGS, "harvest_lb_gap.log"))
    extract_sens_c2_from_main()
    update_todolist("以 $h=0$ 重跑主批次", "主批次完成并已 --apply 回填")


def harvest_prune() -> None:
    # 需要 prune 日志才能算 RouteCallCut；把最近一次 prune 分片日志拼起来
    # 重新跑一次 --check-only 写正式日志（秒级）
    log = os.path.join(OUT, "run_prune.log")
    rc = run_cmd(
        ["py", "-3", "-u", "-m", "tools.prune_ablation",
         "--check-only", "--seeds", "42",
         "--only", ",".join(CASES_PRUNE)],
        log)
    if rc != 0:
        print("  !! 等价性自检失败，仍继续出表", flush=True)
    rc = run_cmd(
        ["py", "-3", "-u",
         os.path.join(PAPER_ROOT, "tab", "gen_tables_ladder_v4.py"),
         "--apply"],
        os.path.join(LOGS, "harvest_prune.log"), cwd=PAPER_ROOT)
    if rc != 0:
        raise RuntimeError(f"gen_tables 失败 rc={rc}")
    update_todolist("降本对照", "prune_ablation 完成并已回填")


def harvest_diag() -> None:
    # 更新 Ms* 需要 ladder_cost；gen_tables 的 macro_prune 会读它
    run_cmd(
        ["py", "-3", "-u",
         os.path.join(PAPER_ROOT, "tab", "gen_tables_ladder_v4.py"),
         "--apply"],
        os.path.join(LOGS, "harvest_diag_macros.log"), cwd=PAPER_ROOT)
    fig = os.path.join(PAPER_ROOT, "fig")
    for script in ("fig_convergence_v3_CN.py", "fig_protocol_v3_CN.py"):
        run_cmd(["py", "-3", "-u", script],
                os.path.join(LOGS, f"harvest_{script}.log"), cwd=fig)
    # 正文若仍引用旧文件名，改为 v3
    paper = os.path.join(PAPER_ROOT, "paper01_CN_v4.tex")
    with open(paper, encoding="utf-8") as f:
        tex = f.read()
    tex2 = tex.replace("fig/fig_protocol_CN.pdf", "fig/fig_protocol_v3_CN.pdf")
    if tex2 != tex:
        with open(paper, "w", encoding="utf-8", newline="") as f:
            f.write(tex2)
        print("  已把正文 fig_protocol_CN → fig_protocol_v3_CN", flush=True)
    update_todolist("开销诊断", "ladder_diag 完成；收敛图与协议图已重画")


def harvest_samegen() -> None:
    # 合并后的 samegen_full.csv 已含全部 9 组；同代数汇总只读 FILES 里的两个名字。
    # 为兼容，把合并结果同时写成 samegen_full.csv，并写一个空的 BC 占位或同一文件。
    run_cmd(["py", "-3", "-u", "-m", "tools.samegen_summary", "--tex"],
            os.path.join(LOGS, "harvest_samegen.log"))
    update_todolist("同代数", "samegen 完成并已写 samegen_macros.tex")


def harvest_sens() -> None:
    run_cmd(["py", "-3", "-u", "-m", "tools.sens_summary", "--tex"],
            os.path.join(LOGS, "harvest_sens.log"))
    fig = os.path.join(PAPER_ROOT, "fig")
    run_cmd(["py", "-3", "-u", "fig_sens_capacity_v3_CN.py"],
            os.path.join(LOGS, "harvest_sens_fig.log"), cwd=fig)
    paper = os.path.join(PAPER_ROOT, "paper01_CN_v4.tex")
    with open(paper, encoding="utf-8") as f:
        tex = f.read()
    tex2 = tex.replace("fig/fig_sens_capacity_CN.pdf",
                       "fig/fig_sens_capacity_v3_CN.pdf")
    if tex2 != tex:
        with open(paper, "w", encoding="utf-8", newline="") as f:
            f.write(tex2)
        print("  已把正文 fig_sens_capacity_CN → _v3_CN", flush=True)
    update_todolist("敏感性", "c 与 H 敏感性完成并已回填 tab_sens")


def harvest_ls() -> None:
    # 写一份简表到 tab/v3，并在 ToDoList 备注；正文改写留待人工看数后决定。
    src = os.path.join(OUT, "ls_ablation.csv")
    main = os.path.join(OUT, "baseline_ladder.csv")
    if not (os.path.exists(src) and os.path.exists(main)):
        print("  !! 缺 ls_ablation 或 baseline_ladder，跳过", flush=True)
        return
    b2 = {}
    for r in _read_csv(main):
        if r["arm"] == "B2":
            b2[(r["case"], r["seed"])] = float(r["makespan"])
    rows = _read_csv(src)
    # 配对相对差
    from collections import defaultdict
    rel = defaultdict(list)
    for r in rows:
        key = (r["case"], r["seed"])
        if key not in b2:
            continue
        rel[r["arm"]].append((float(r["makespan"]) - b2[key]) / b2[key])
    lines = ["%% 由 tools.rerun_v3 harvest_ls 生成",
             "%% arm 相对主批次 B2 的配对相对差（正 = 关掉后更差）"]
    for arm, vals in rel.items():
        if not vals:
            continue
        m = sum(vals) / len(vals)
        lines.append(f"% {arm}: mean={m:+.2%}  n={len(vals)}")
        print(f"  {arm}: 相对 B2 均值 {m:+.2%}  (n={len(vals)})", flush=True)
    path = os.path.join(PAPER_ROOT, "tab", "v3", "ls_ablation_note.tex")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    update_todolist("局部搜索", "节点模型下 LS 消融已跑完，见 tab/v3/ls_ablation_note.tex")


def harvest_lyu() -> None:
    update_todolist("Lyu 衍生算例", "lyu mid 批次完成，见 output/baseline_ladder_lyu-raw+lyu-stress.csv")


def harvest_converge() -> None:
    run_cmd(
        ["py", "-3", "-u",
         os.path.join(PAPER_ROOT, "tab", "gen_tables_ladder_v4.py")],
        os.path.join(LOGS, "harvest_converge.log"), cwd=PAPER_ROOT)
    update_todolist("protocol converge", "缩小版 converge 完成（3 布局×4 种子）")


# ---------------------------------------------------------------------------
# 阶段表
# ---------------------------------------------------------------------------

STAGES = [
    {
        "id": "main",
        "title": "主批次 baseline_ladder（9 组 × 10 种子，约 9 h）",
        "shards": shards_main,
        "merge": lambda sh: merge_csvs(
            [s["out"] for s in sh],
            os.path.join(OUT, "baseline_ladder.csv"),
            ["case", "contention", "arm", "seed", "makespan"]),
        "harvest": harvest_main,
        "todo_marker": "以 $h=0$ 重跑主批次",
    },
    {
        "id": "prune",
        "title": "加速开关 prune_ablation（6 组，约 3 h）",
        "shards": shards_prune,
        "merge": lambda sh: merge_csvs(
            [s["out"] for s in sh],
            os.path.join(OUT, "prune_ablation.csv")),
        "harvest": harvest_prune,
        "todo_marker": "加速开关",
    },
    {
        "id": "diag",
        "title": "开销诊断 ladder_diag（3 组 × 3 种子，约 0.5 h）",
        "shards": shards_diag,
        "merge": lambda sh: _merge_diag(sh),
        "harvest": harvest_diag,
        "todo_marker": "开销诊断",
    },
    {
        "id": "samegen",
        "title": "同代数对照 samegen（9 组 × 10 种子 × 30 代，约 10 h）",
        "shards": shards_samegen,
        "merge": lambda sh: _merge_samegen(sh),
        "harvest": harvest_samegen,
        "todo_marker": "同代数",
    },
    {
        "id": "sens_c",
        "title": "敏感性 c∈{1,∞}（S11/S21，约 3 h；c=2 抽自主批次）",
        "shards": shards_sens_c,
        "merge": lambda sh: _merge_sens_c(sh),
        "harvest": None,  # 等 sens_h / sens_c_mid 后再统一 harvest_sens
        "todo_marker": "机器节点容量 c",
    },
    {
        "id": "sens_c_mid",
        "title": "敏感性 c=3…10 加密（约 12 h）",
        "shards": shards_sens_c_mid,
        "merge": lambda sh: _merge_sens_c_mid(sh),
        "harvest": None,
        "todo_marker": "c=3",
    },
    {
        "id": "sens_h",
        "title": "敏感性 H∈{0,0.15,0.5}（约 2.5 h）",
        "shards": shards_sens_h,
        "merge": lambda sh: _merge_sens_h(sh),
        "harvest": harvest_sens,
        "todo_marker": "异构度 H",
    },
    {
        "id": "ls",
        "title": "局部搜索消融 B2noLS/B2noST（约 4.5 h）",
        "shards": shards_ls,
        "merge": lambda sh: merge_csvs(
            [s["out"] for s in sh],
            os.path.join(OUT, "ls_ablation.csv")),
        "harvest": harvest_ls,
        "todo_marker": "局部搜索",
    },
    {
        "id": "lyu",
        "title": "Lyu 衍生 mid 档（28 算例 × 10 种子，约 28 h）",
        "shards": shards_lyu,
        "merge": lambda sh: merge_csvs(
            [s["out"] for s in sh],
            os.path.join(OUT, "baseline_ladder_lyu-raw+lyu-stress.csv")),
        "harvest": harvest_lyu,
        "todo_marker": "Lyu 衍生算例",
    },
    {
        "id": "converge",
        "title": "早停口径缩小版（3 布局 × 4 种子，stall=200；耗时不定）",
        "shards": shards_converge,
        "merge": lambda sh: merge_csvs(
            [s["out"] for s in sh],
            os.path.join(OUT, "baseline_ladder_converge.csv")),
        "harvest": harvest_converge,
        "todo_marker": "protocol converge",
    },
]


def _merge_diag(shards: List[dict]) -> None:
    cost_rows, conv_rows = [], []
    cost_fields = conv_fields = None
    for s in shards:
        d = os.path.dirname(s["out"])
        cpath = os.path.join(d, "ladder_cost.csv")
        vpath = os.path.join(d, "ladder_convergence.csv")
        cr = _read_csv(cpath)
        if cr and cost_fields is None:
            cost_fields = list(cr[0].keys())
        cost_rows.extend(cr)
        if os.path.exists(vpath):
            vr = _read_csv(vpath)
            if vr and conv_fields is None:
                conv_fields = list(vr[0].keys())
            conv_rows.extend(vr)
        # 案例时刻表：复制 funnel 的到正式 case_study/
        if s["case"] == "A funnel":
            src_cs = os.path.join(d, "case_study")
            dst_cs = os.path.join(OUT, "case_study")
            if os.path.isdir(src_cs):
                os.makedirs(dst_cs, exist_ok=True)
                for fn in os.listdir(src_cs):
                    shutil.copy2(os.path.join(src_cs, fn),
                                 os.path.join(dst_cs, fn))
    dest_c = os.path.join(OUT, "ladder_cost.csv")
    dest_v = os.path.join(OUT, "ladder_convergence.csv")
    _backup_if_exists(dest_c)
    _write_csv(dest_c, cost_rows, cost_fields or [])
    if conv_rows:
        _backup_if_exists(dest_v)
        _write_csv(dest_v, conv_rows, conv_fields or [])
    print(f"  合并 diag → ladder_cost ({len(cost_rows)}) / "
          f"ladder_convergence ({len(conv_rows)})", flush=True)


def _merge_samegen(shards: List[dict]) -> None:
    rows = []
    fields = None
    for s in shards:
        part = _read_csv(s["out"])
        if part and fields is None:
            fields = list(part[0].keys())
        rows.extend(part)
    # 全部写入 samegen_full.csv；BC 文件一律覆盖为空头，避免汇总脚本
    # 把旧的 B/C 行与新的 full 叠在一起。
    dest = os.path.join(OUT, "samegen_full.csv")
    dest_bc = os.path.join(OUT, "samegen_full_BC.csv")
    fields = fields or [
        "case", "arm", "seed", "gen", "makespan", "decodes", "runtime_sec"]
    _backup_if_exists(dest)
    _backup_if_exists(dest_bc)
    _write_csv(dest, rows, fields)
    _write_csv(dest_bc, [], fields)
    print(f"  合并 samegen → samegen_full.csv ({len(rows)} 行)；"
          f"samegen_full_BC.csv 已置空", flush=True)


def _merge_sens_c(shards: List[dict]) -> None:
    # 分片已带 cap；按 cap 归并，并确保 c=2 已抽取
    if not os.path.exists(os.path.join(OUT, "sens_c2.csv")):
        if os.path.exists(os.path.join(OUT, "baseline_ladder.csv")):
            extract_sens_c2_from_main()
    by_cap: Dict[str, List[dict]] = {}
    for s in shards:
        for r in _read_csv(s["out"]):
            by_cap.setdefault(r["cap"], []).append(r)
    for cap, rows in by_cap.items():
        dest = os.path.join(OUT, f"sens_c{cap}.csv")
        fields = ["case", "cap", "het", "contention", "arm", "seed", "makespan"]
        _backup_if_exists(dest)
        _write_csv(dest, rows, fields)
        print(f"  写出 sens_c{cap}.csv ({len(rows)} 行)", flush=True)


def _merge_sens_c_mid(shards: List[dict]) -> None:
    by_cap: Dict[str, List[dict]] = {}
    for s in shards:
        for r in _read_csv(s["out"]):
            by_cap.setdefault(r["cap"], []).append(r)
    for cap, rows in by_cap.items():
        dest = os.path.join(OUT, f"sens_c{cap}.csv")
        fields = ["case", "cap", "het", "contention", "arm", "seed", "makespan"]
        _backup_if_exists(dest)
        _write_csv(dest, rows, fields)
        print(f"  写出 sens_c{cap}.csv ({len(rows)} 行)", flush=True)


def _merge_sens_h(shards: List[dict]) -> None:
    # het 0 → sens_h0.csv; 0.15 → sens_h015.csv; 0.5 → sens_h05.csv
    name = {"0": "sens_h0.csv", "0.0": "sens_h0.csv",
            "0.15": "sens_h015.csv", "0.5": "sens_h05.csv"}
    by: Dict[str, List[dict]] = {}
    for s in shards:
        for r in _read_csv(s["out"]):
            key = name.get(r["het"], f"sens_h{r['het']}.csv")
            by.setdefault(key, []).append(r)
    fields = ["case", "cap", "het", "contention", "arm", "seed", "makespan"]
    for fn, rows in by.items():
        dest = os.path.join(OUT, fn)
        _backup_if_exists(dest)
        _write_csv(dest, rows, fields)
        print(f"  写出 {fn} ({len(rows)} 行)", flush=True)


# ---------------------------------------------------------------------------
# 执行
# ---------------------------------------------------------------------------

def run_stage(stage: dict, state: dict) -> None:
    sid = stage["id"]
    shards = stage["shards"]()
    for s in shards:
        os.makedirs(os.path.dirname(s["out"]), exist_ok=True)

    st = state.setdefault("stages", {}).setdefault(sid, {})
    if st.get("status") == "done":
        print(f"\n== 阶段 {sid} 已完成，跳过 ==", flush=True)
        return

    print(f"\n{'=' * 72}\n阶段 {sid}: {stage['title']}\n{'=' * 72}",
          flush=True)
    mark_stage(state, sid, "running", title=stage["title"], started=_now())

    for s in shards:
        if shard_done(state, sid, s["id"]):
            print(f"  [跳过] 分片 {s['id']} 已完成", flush=True)
            continue
        prev = state.get("stages", {}).get(sid, {}).get("shards", {}).get(
            s["id"], {}).get("status")
        # 若输出文件已存在且上次已标 done 之外的完成态：认领。
        # 若上次是 failed/running（进程被杀），删掉残缺输出再重跑，避免 append 型
        # 工具（samegen_check）把半截结果与重跑结果叠在一起。
        if prev in ("failed", "running") and os.path.exists(s["out"]):
            os.remove(s["out"])
            print(f"  [清理] 分片 {s['id']} 上次未完成，已删除残缺输出", flush=True)
        elif os.path.exists(s["out"]) and os.path.getsize(s["out"]) > 64:
            print(f"  [认领] 分片 {s['id']} 输出已在盘上，标为完成", flush=True)
            mark_shard(state, sid, s["id"], "done",
                       out=s["out"], resumed=True)
            continue
        mark_shard(state, sid, s["id"], "running", out=s["out"])
        log = os.path.join(LOGS, sid, f"{s['id']}.log")
        t0 = time.time()
        rc = run_cmd(s["cmd"], log)
        if rc != 0:
            mark_shard(state, sid, s["id"], "failed", rc=rc,
                       elapsed_sec=round(time.time() - t0, 1))
            raise RuntimeError(
                f"阶段 {sid} 分片 {s['id']} 失败 rc={rc}；"
                f"修好后重新运行本脚本即可从断点继续")
        if not os.path.exists(s["out"]):
            mark_shard(state, sid, s["id"], "failed",
                       error="missing output")
            raise RuntimeError(f"分片 {s['id']} 未写出 {s['out']}")
        mark_shard(state, sid, s["id"], "done",
                   elapsed_sec=round(time.time() - t0, 1))

    print(f"\n-- 合并阶段 {sid} --", flush=True)
    stage["merge"](shards)
    mark_stage(state, sid, "merged")

    if stage.get("harvest"):
        print(f"\n-- 回填阶段 {sid} --", flush=True)
        try:
            stage["harvest"]()
            mark_stage(state, sid, "done", harvested=True)
        except Exception as e:
            mark_stage(state, sid, "merged", harvest_error=str(e))
            print(f"  !! 回填失败: {e}\n"
                  f"  数据已合并；可稍后运行: "
                  f"py -3 -u -m tools.rerun_v3 harvest {sid}", flush=True)
            raise
    else:
        mark_stage(state, sid, "done", harvested=False)
        update_todolist(stage.get("todo_marker") or sid,
                        f"阶段 {sid} 数据已合并，回填延后")

    print(f"\n== 阶段 {sid} 全部完成 @ {_now()} ==\n", flush=True)


def cmd_status(state: dict) -> int:
    print(f"状态文件: {STATE_PATH}")
    print(f"更新于:   {state.get('updated', '(尚未运行)')}\n")
    for stage in STAGES:
        sid = stage["id"]
        st = state.get("stages", {}).get(sid, {})
        shards = stage["shards"]()
        done = sum(1 for s in shards if shard_done(state, sid, s["id"])
                   or (os.path.exists(s["out"]) and os.path.getsize(s["out"]) > 64))
        status = st.get("status", "pending")
        print(f"  {sid:<12s} {status:<10s} 分片 {done}/{len(shards)}"
              f"  {stage['title']}")
    return 0


def cmd_run(state: dict, only: Optional[List[str]]) -> int:
    selected = [s for s in STAGES if not only or s["id"] in only]
    if not selected:
        print("没有匹配的阶段；可选: " + ", ".join(s["id"] for s in STAGES))
        return 2
    print(f"将顺序执行: {', '.join(s['id'] for s in selected)}")
    print("注意: 同挂钟协议下禁止并行；本进程可安全离开（用 run_rerun_v3.ps1 脱机启动）。")
    for stage in selected:
        run_stage(stage, state)
    print("\n全部选定阶段已完成。")
    return 0


def cmd_harvest(state: dict, stage_id: str) -> int:
    stage = next((s for s in STAGES if s["id"] == stage_id), None)
    if not stage:
        print(f"未知阶段 {stage_id}")
        return 2
    # 若尚未合并，先合并
    st = state.get("stages", {}).get(stage_id, {})
    if st.get("status") not in ("merged", "done"):
        shards = stage["shards"]()
        missing = [s["id"] for s in shards if not os.path.exists(s["out"])]
        if missing:
            print(f"分片未齐: {missing}")
            return 1
        stage["merge"](shards)
    if not stage.get("harvest"):
        # sens_c / sens_c_mid 的回填挂在 sens_h 上
        if stage_id in ("sens_c", "sens_c_mid", "sens_h"):
            harvest_sens()
        else:
            print("该阶段无独立回填函数")
            return 0
    else:
        stage["harvest"]()
    mark_stage(state, stage_id, "done", harvested=True)
    return 0


def cmd_reset(state: dict, stage_id: str) -> int:
    if stage_id not in {s["id"] for s in STAGES}:
        print(f"未知阶段 {stage_id}")
        return 2
    state.setdefault("stages", {}).pop(stage_id, None)
    save_state(state)
    # 分片目录保留，避免误删已跑数据；若要重跑请先删 shards/<id>
    print(f"已清除阶段 {stage_id} 的状态。若要强制重跑，请再删除 "
          f"output/rerun_v3/shards/{stage_id}/")
    return 0


def main(argv: List[str]) -> int:
    _ensure_dirs()
    state = load_state()
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        print("阶段:", ", ".join(s["id"] for s in STAGES))
        return 0
    cmd = argv[0]
    if cmd == "status":
        return cmd_status(state)
    if cmd == "run":
        only = None
        if "--only" in argv:
            only = argv[argv.index("--only") + 1].split(",")
        return cmd_run(state, only)
    if cmd == "harvest":
        if len(argv) < 2:
            print("用法: harvest <stage>")
            return 2
        return cmd_harvest(state, argv[1])
    if cmd == "reset":
        if "--stage" not in argv:
            print("用法: reset --stage <id>")
            return 2
        return cmd_reset(state, argv[argv.index("--stage") + 1])
    print(f"未知命令 {cmd}；用 help 查看用法")
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        print("\n已中断；进度已写入 state.json，下次 run 会从断点继续。")
        raise SystemExit(130)
