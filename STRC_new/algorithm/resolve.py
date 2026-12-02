"""R0 / R0+:在走廊阻断下用 clbs GA 重解(与 R2 共享下层路由)。

R0 / R0+: re-solve with the clbs GA under corridor blockage (sharing the lower-layer router with R2).
"""
from __future__ import annotations

import time
from typing import List, Optional

from algorithm.block_context import corridor_block_active
from algorithm.clbs_bridge import (
    GAConfig,
    Instance,
    Network,
    clbs_ga,
    run_ga,
    validate,
)
from algorithm.disturbance import Disturbance
from algorithm.metrics import evaluate_deviation
from algorithm.repair import RepairResult
from algorithm.schedule_io import ScheduleBundle, reservations_from_result


def _check_block_free(result, dist: Disturbance) -> List[str]:
    from algorithm.block_context import effective_block_windows
    reservations = reservations_from_result(result)
    blocks = effective_block_windows(dist, reservations)
    if not blocks:
        return []
    errs = []
    for r in reservations:
        if r.task == "__BLOCK__":
            continue
        for cid, t0, t1 in blocks:
            if r.corridor == cid and r.overlaps(t0, t1):
                errs.append(f"uses blocked corridor: {r.task}")
                break
    return errs


def resolve_r0(
    inst: Instance,
    net: Network,
    bundle: ScheduleBundle,
    dist: Disturbance,
    *,
    budget_sec: float,
    seed: int = 42,
    hot: bool = False,
    pop: int = 40,
    **kwargs,
) -> RepairResult:
    """R0 冷启动 / R0+ 热启动:同挂钟预算下在阻断后的网络上跑闭环 GA。

    默认 respect_a2=True:解码走固定前缀,已完成占用不回溯。旧的从 t=0 重放
    仅在显式 respect_a2=False 时保留,供对照审计。

    R0 cold start / R0+ warm start: run the closed-loop GA on the blocked network under the same wall-clock budget.

    Default respect_a2=True: decoding uses a fixed prefix, and finished occupations are not revised. The old replay from t=0 is kept only when respect_a2=False is set explicitly, for a comparative audit.
    """
    t0 = time.perf_counter()
    cfg = GAConfig(
        pop=pop,
        max_gen=int(kwargs.get("max_gen", 10_000)),
        stall_gen=int(kwargs.get("stall_gen", 10_000)),
        seed=seed,
        dispatch="exact",
        use_conflict_ops=False,
        time_budget_sec=float(budget_sec),
    )
    seed_chrom = {"ma": dict(bundle.ma), "os": list(bundle.os_seq)}
    respect_a2 = bool(kwargs.get("respect_a2", True))

    # 热启动:把原方案放进初始种群第 0 位 / Warm start: place the original plan at index 0 of the initial population
    orig_init = clbs_ga.init_population
    orig_decode = clbs_ga.decode

    def hot_init(inst_, cfg_, rng):
        pop_list = orig_init(inst_, cfg_, rng)
        pop_list[0] = clbs_ga.clone(seed_chrom)
        return pop_list

    def a2_decode(inst_, net_, ma_, os_, **dkw):
        from algorithm.prefix_decode import decode_from_now
        return decode_from_now(inst_, net_, ma_, os_, bundle, dist, **dkw)

    try:
        if hot:
            clbs_ga.init_population = hot_init
        if respect_a2:
            clbs_ga.decode = a2_decode
            out = run_ga(inst, net, cfg, conflict_free=True, use_ls=False)
        else:
            with corridor_block_active(dist):
                out = run_ga(inst, net, cfg, conflict_free=True, use_ls=False)
    finally:
        clbs_ga.init_population = orig_init
        clbs_ga.decode = orig_decode

    result = out["best_result"]
    errs = validate(inst, result.to_timetable())
    errs.extend(_check_block_free(result, dist))
    wall_ms = (time.perf_counter() - t0) * 1000
    # 挂钟可能略超预算(代末检查);如实记录 / Wall-clock may slightly exceed the budget (checked at generation end); record it as is
    ok = not errs
    dev = evaluate_deviation(bundle.result, result) if ok else None
    return RepairResult(
        feasible=ok,
        closure_size=0,
        release_size=0,
        level_used=None,
        makespan=result.makespan if ok else None,
        makespan_ref=bundle.makespan,
        deviation=dev,
        wall_ms=wall_ms,
        result=result if ok else None,
        errors=errs,
        meta={
            "arm": "R0+" if hot else "R0",
            "budget_sec": budget_sec,
            "generations": out.get("generations"),
            "decodes": out.get("decodes"),
            "stopped_by": out.get("stopped_by"),
            "runtime_sec": out.get("runtime_sec"),
            "history": out.get("history"),
            "history_sec": out.get("history_sec"),
            "raw_makespan": result.makespan,
            "respect_a2": respect_a2,
        },
    )
