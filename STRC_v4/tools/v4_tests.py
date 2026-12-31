"""tab:boundary / tab:ablation 的表体与全部推断性检验(Holm 校正)。

Rows of tab:boundary and tab:ablation, plus every inferential test with Holm correction.
Run: python -m tools.v4_tests
"""
import csv
import math
import os
import statistics as st

from tools.paper_numbers import _signrank_p

EXP = os.path.join(os.path.dirname(__file__), "..", "experiments")
SETS = [("main", "full", "cheap_baselines.csv"), ("main", "L5", "cheap_baselines_L5.csv"),
        ("main", "L2", "cheap_baselines_L2.csv"), ("scale", "full", "cheap_scale_full.csv"),
        ("scale", "L5", "cheap_scale_L5.csv"), ("scale", "L2", "cheap_scale_L2.csv"),
        ("grid", "full", "cheap_grid_full.csv"), ("grid", "L5", "cheap_grid_L5.csv"),
        ("grid", "L2", "cheap_grid_L2.csv")]


def load(fn):
    by = {}
    for r in csv.DictReader(open(os.path.join(EXP, fn), encoding="utf-8")):
        by.setdefault((r["instance"], r["seed"]), {})[r["arm"]] = r
    return by


def feas(r):
    return r is not None and r["feasible"] == "True"


def pairs(by, a, b):
    return [(v[a], v[b]) for v in by.values() if feas(v.get(a)) and feas(v.get(b))]


def test(d):
    nz = [x for x in d if abs(x) > 1e-12]
    if len(nz) < 6:
        return None, len(nz)
    # 正态近似(并列取平均秩),与论文所列 p 值同一算法 / normal approximation, as reported in the paper
    return _signrank_p(nz), len(nz)


def wtl(d, eps=1e-9):
    return (sum(x < -eps for x in d), sum(abs(x) <= eps for x in d), sum(x > eps for x in d))


def main():
    tests, rows_b, rows_a = [], [], []
    for batch, blk, fn in SETS:
        by = load(fn)
        pr = pairs(by, "R2", "RA")
        dres = [float(x["res_frac"]) - float(y["res_frac"]) for x, y in pr]
        dcm = [float(x["makespan"]) - float(y["makespan"]) for x, y in pr]
        p, nz = test(dres)
        if p is not None:
            tests.append((f"R2-RA res {batch} {blk}", p))
        walive = st.mean(int(x["n_W"]) / int(x["alive_tasks"]) for x, _ in pr)
        rows_b.append((batch, blk, len(pr), walive, st.mean(dres), wtl(dres), wtl(dcm), p,
                       st.mean(float(x["makespan"]) / float(y["makespan"]) for x, y in pr),
                       st.median(float(x["wall_ms"]) / float(y["wall_ms"]) for x, y in pr)))
        fe = tuple(sum(feas(v.get(a)) for v in by.values()) for a in ("RAF", "RA", "R2"))
        cells = []
        for a, b in (("RA", "RAF"), ("R2", "RAF")):
            pr = pairs(by, a, b)
            dr = st.mean(float(x["res_frac"]) - float(y["res_frac"]) for x, y in pr)
            dc = st.mean((float(x["makespan"]) - float(y["makespan"])) / float(y["makespan"])
                         for x, y in pr) * 100
            lr = [math.log(float(x["wall_ms"]) / float(y["wall_ms"])) for x, y in pr]
            tr = st.median(float(x["wall_ms"]) / float(y["wall_ms"]) for x, y in pr)
            pp = None
            if a == "RA":
                pp, _ = test(lr)
                tests.append((f"RA-RAF time {batch} {blk}", pp))
            cells.append((len(pr), dr, dc, tr, pp))
        rows_a.append((batch, blk, fe, cells))
    by = load("cheap_baselines.csv")
    pr = pairs(by, "R2", "RD")
    deg = [(float(x["makespan"]) - float(x["makespan_ref"])) / float(x["makespan_ref"])
           - (float(y["makespan"]) - float(y["makespan_ref"])) / float(y["makespan_ref"]) for x, y in pr]
    p, _ = test(deg)
    tests.append(("R2-RD deg main full", p))

    order = sorted(range(len(tests)), key=lambda i: tests[i][1])
    m, adj, run = len(tests), [None] * len(tests), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * tests[i][1]))
        adj[i] = run
    holm = {name: a for (name, _), a in zip(tests, adj)}
    print(f"== tests (m={m}) ==")
    for (name, p), a in zip(tests, adj):
        print(f"  {name:28s} p={p:.3g}  holm={a:.3g}")
    print("== tab:boundary ==")
    for batch, blk, n, wa, dr, w1, w2, p, cr, tr in rows_b:
        h = holm.get(f"R2-RA res {batch} {blk}")
        print(f"  {batch:5s} {blk:4s} n={n}  W/alive {wa:.3f}  dres {dr:+.3f}  res W/T/L {w1}  "
              f"Cmax W/T/L {w2}  holm {'---' if h is None else f'{h:.2g}'}  Cmax ratio {cr:.3f}  time {tr:.2f}")
    print("== tab:ablation (UR vs RR | STRC vs RR) ==")
    for batch, blk, fe, cells in rows_a:
        (n1, dr1, dc1, tr1, p1), (n2, dr2, dc2, tr2, _) = cells
        h = holm[f"RA-RAF time {batch} {blk}"]
        print(f"  {batch:5s} {blk:4s} feas RR/UR/STRC {fe}  UR-RR dres {dr1:+.3f} dC {dc1:+.2f}% time {tr1:.2f} "
              f"holm {h:.2g} | STRC-RR dres {dr2:+.3f} dC {dc2:+.2f}% time {tr2:.2f}")


if __name__ == "__main__":
    main()
