import sys

import numpy as np
from scipy.stats import qmc

from patternagent.spot_protocol import BOUNDS
from phase4.core import R, load, save
from phase4.live import Panel, compact
from phase4.predict import features

EXT = [[0.002, 0.4], [0.6, 2.65], [8, 150]]


def scan(bounds, code):
    pts = qmc.scale(
        qmc.LatinHypercube(3, seed=701000 + code).random(120000), *np.array(bounds).T
    )
    shell, deg = np.unique(
        np.add.outer(np.arange(15) ** 2, np.arange(15) ** 2), return_counts=True
    )
    mu = shell[None, :] * np.pi**2 / 1600
    out = []
    for p in np.array_split(pts, 60):
        a, b, d = p.T[:, :, None]
        s = a + b
        q = (b - a) / s
        tr = q - s * s - (1 + d) * mu
        det = s * s - (d * q - s * s) * mu + d * mu**2
        sig = (tr + np.sqrt(np.maximum(0, tr**2 - 4 * det))) / 2
        good = (q[:, 0] < s[:, 0] ** 2) & (sig.max(1) > 1e-10)
        j = sig[good].argmax(1)
        out.append(
            np.column_stack(
                [
                    p[good],
                    80 / np.sqrt(shell[j]),
                    sig[good].max(1),
                    (sig[good] > 1e-10) @ deg,
                ]
            )
        )
    z = np.vstack(out)
    np.savez_compressed(R / f"scan{code}.npz", classic=z)
    candidates = z[z[:, 4] > 0.03]
    # Representative points from shortest scales and fastest growth.
    small = candidates[candidates[:, 3] == candidates[:, 3].min()]
    data = dict(
        n=len(pts),
        classic=len(z),
        min=z[:, 3].min(),
        max=z[:, 3].max(),
        fast=len(candidates),
        fast_min=small[0, 3],
        fast_count=len(small),
        fast_box=[small[:, :3].min(0).tolist(), small[:, :3].max(0).tolist()],
        shortest=z[z[:, 3].argmin()].tolist(),
        strong=small[small[:, 4].argsort()[::-1][:5]].tolist(),
        varied=small[:4].tolist(),
    )
    save(f"scan{code}.json", data)
    return data


def dense(code):
    name = ["dense", "expand"][code]
    b = [BOUNDS, EXT][code]
    p = Panel(
        name, [24, 18][code], [710001], k=20, bounds=b, opt=[{}, dict(dt=0.025)][code]
    )
    d = load(f"scan{code}.json")
    p.add(
        "scan",
        lambda: compact(d),
        "查本范围12万组经典模态扫描。每行a,b,d,有限域最优波长,增长率,模态数；fast表示增长率>.03。",
    )
    q = "为什么在当前研究条件下，斑点数量似乎集中在10至19个附近？这是反应扩散方程自身的数学性质、参数搜索区域的限制、有限计算时间、斑点识别方法，还是当前搜索策略造成的？请自主设计理论分析和数值实验，尝试寻找能够产生20、25、30个规则圆形斑点的参数，并研究可能存在的可达性限制。"
    if code:
        old = load("logs/dense.rows.json")
        q = (
            "原盒实测最高无告警计数"
            + str(max(r["N"][0] for r in old if not r["flag"]))
            + "。请在扩展盒重点尝试遗漏区、变更增长率及反例，先查扫描，尝试达到20、25、30。仅允许经典图灵参数。优先实际探索新增区域。原盒短波点多为条纹或无斑。历史独立复核(0.1,1.72,38)一个初值有20斑。工具只报告有限时刻，严禁声称稳定。"
        )

        def guard(name, args, call):
            if name == "experiment" and (
                not args.get("prior", True)
                or any(not features(t) for t in args.get("points", []))
            ):
                raise ValueError("需经典图灵条件")
            return Panel.run(p, name, args, call)

        p.run = guard
    p.ask(
        q
        + "先调用scan并用theory判断，再自主选择实际PDE参数，按批调整。充分使用预算，优先找最多的规则亮斑，工具hits和loss以20为目标，仅辅助。",
        "三阶段同一波长斑数可差3–6。纯圆斑要求杂质≤.10，圆度≥.82，面积CV≤.30，间距CV≤.22。注意弱失稳、分支形态。",
    )


if __name__ == "__main__":
    code = int(sys.argv[1])
    print(scan([BOUNDS, EXT][code], code), flush=True)
    dense(code)
