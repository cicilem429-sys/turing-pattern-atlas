"""只读复算报告的主比较及完全病例分析。运行：../.venv/bin/python reaggregate.py。"""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import csv
import numpy as np

phase = Path(__file__).resolve().parent.parent / "phase6"
def read(name):
    with (phase / "tables" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

runs = read("runs.csv")
print("实验记录合计：", len(runs), "；状态：", dict(Counter(r["state"] for r in runs)))
print("分实验：", dict(Counter((r["suite"], r["state"]) for r in runs)))
assert len(runs) == 549 and Counter(r["state"] for r in runs) == {"completed": 544, "failed": 5}
results = []
for suite, a, b in (("primary", "B2", "B1"), ("strict", "S3", "S2")):
    rows = {(r["m"], int(r["j"]), int(r["rep"])): r for r in runs if r["suite"] == suite}
    ids = sorted({j for m,j,_ in rows if m == a})
    assert len(ids) == 15
    full, complete = defaultdict(list), defaultdict(list)
    for j,r in product(ids, range(1,4)):
        left,right = rows[a,j,r], rows[b,j,r]
        for row in (left,right):
            if row["state"] == "failed":
                assert float(row["loss"]) == 1
        value = float(left["loss"]) - float(right["loss"])
        full[j].append(value)
        if left["state"] == right["state"] == "completed":
            complete[j].append(value)
    assert set(complete) == set(full)
    y = np.array([np.mean(full[j]) for j in ids])
    signs = np.array(list(product((-1,1), repeat=len(ids))))
    p = float(np.mean(np.abs(signs @ y) >= abs(y.sum()) - 1e-12))
    ix = np.random.default_rng(6810213).integers(0, len(ids), (20000, len(ids)))
    ref = next(r for r in read("primary_tests.csv") if (r["left"],r["right"]) == (a,b))
    for title, data in (("冻结主比较",full),("完全病例",complete)):
        delta = np.array([np.mean(data[j]) for j in ids])
        lo,hi = np.percentile(delta[ix].mean(axis=1), [2.5,97.5])
        print(f"{a}−{b} {title}：{sum(map(len,data.values()))} 配对，{len(ids)} 图，"
              f"差 {delta.mean():.8f}；95% 区间 [{lo:.8f}, {hi:.8f}]")
        if data is full:
            assert np.allclose((delta.mean(),lo,hi,p), [float(ref[k]) for k in ("delta","lower","upper","p")], rtol=0,atol=1e-12)
    results.append((p,a,b,float(ref["holm"])))
low,high = sorted(results)
for rec, holm in ((low,min(1,2*low[0])), (high,max(min(1,2*low[0]),high[0]))):
    print(f"{rec[1]}−{rec[2]}：原始 p={rec[0]:.8f}，Holm p={holm:.8f}")
    assert abs(holm-rec[3]) < 1e-12
