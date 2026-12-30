from phase6.core import *
from phase6.trial import stopped, Trial

ORIG = [
    "../phase5/runs/u2M1/21",
    "../phase5/runs/v2M2/13",
    "../phase5/runs/w3M4/08",
    "../phase4/high/f8/0",
    "../phase4/diag/r/0",
]
QH = """第五阶段中，在小 a、中等 b 和较低 d 的部分参数区域，偶然发现了20个及22个斑点的数值实例。

请结合图灵失稳理论、失稳模态、非线性演化、初始扰动频谱和边界效应，自主提出可能的数学解释及可以验证的猜想，并设计小规模实验寻找支持证据或反例。"""


def requests():
    for i, p in enumerate(ORIG):
        r = load(p + "/m.json")
        assert r["N"] == [20, 20, 22, 20, 20][i]
        for j, (n, dt) in enumerate(
            [
                (96, 0.05),
                (144, 0.05),
                (192, 0.05),
                (96, 0.025),
                (96, 0.0125),
                (144, 0.025),
                (192, 0.0125),
            ]
        ):
            yield (
                f"high/h{i}/g{j}",
                r["theta"],
                r["seed"],
                None,
                20,
                dict(n=n, dt=dt, frames=41 if j == 0 else 2),
            )
        yield (
            f"high/h{i}/long",
            r["theta"],
            r["seed"],
            None,
            20,
            dict(T=1200, frames=81),
        )
        for j in range(20):
            yield (f"high/h{i}/seed{j:02d}", r["theta"], 6950000 + j, None, 20)


def one(q):
    if not stopped():
        run(q)


def explore():
    Trial(
        dict(
            name="hypothesis",
            method="B2",
            t="hyp",
            seed=6960000,
            rng=6900000,
            rep=1,
            cap=12,
            img=None,
            k=20,
            question=QH
            + " 五组旧参数及其原计数为"
            + dump(
                [(load(p + "/m.json")["theta"], load(p + "/m.json")["N"]) for p in ORIG]
            )
            + "。新扰动固定为6960000，以20斑评分。",
        )
    ).solve()


if __name__ == "__main__":
    import sys

    if "explore" in sys.argv:
        explore()
    else:
        with ProcessPoolExecutor(8) as ex:
            list(ex.map(one, requests()))
