"""Pre-PDE features, parameter-block validation, frozen fit and unseen test."""

import time

import numpy as np

from patternagent.theory import growth, theory
from phase4.core import load, save
from phase4.live import Panel, string


def features(t):
    a, b, d = t
    s = a + b
    q = (b - a) / s
    r = theory(*t)
    if not r["turing"]:
        return {}
    lo, hi = r["band"]
    shells = (
        np.unique(np.add.outer(np.arange(18) ** 2, np.arange(18) ** 2))
        * np.pi**2
        / 1600
    )
    g = np.sort(growth(*t, shells))
    x = 1600 / r["dominant"]["wavelength"] ** 2
    return dict(
        X=x,
        sqrtX=np.sqrt(x),
        X2=x * x,
        rate=g[-1],
        gap=g[-1] - g[-2],
        width=np.sqrt(hi) - np.sqrt(lo),
        modes=r["modes"],
        q=q,
        s=s,
        v=b / s**2,
        a=a,
        b=b,
        d=d,
        trace=q - s * s,
        logd=np.log(d),
        Xrate=x * g[-1],
        Xq=x * q,
        Xs=x * s,
    )


def training():
    src = load("../phase3/all.json")
    rows = {
        tuple(r[k] for k in "abd"): r
        for r in src
        if r["role"] == "search" and not r["flagged"]
    }
    return [
        (features(t), r["count"])
        for t, r in rows.items()
        if r["count"] >= 2 and r["impurity"] <= 0.1 and r["theory"]
    ]


def metric(y, p):
    e = np.asarray(p) - y
    return dict(
        n=len(e),
        mae=np.mean(abs(e)),
        rmse=np.mean(e**2) ** 0.5,
        r2=1 - np.sum(e**2) / np.sum((y - y.mean()) ** 2) if y.std() > 0 else None,
        quant=np.percentile(e, [5, 25, 50, 75, 95]),
    )


def fit(cols):
    data = training()
    assert 1 <= len(cols) <= 6 and set(cols) <= data[0][0].keys()
    X = np.array([[1] + [r[k] for k in cols] for r, _ in data])
    y = np.array([v for _, v in data], float)
    res = []
    bad = []
    for col in ["a", "b", "d"]:
        v = np.array([r[col] for r, _ in data])
        pred = y.copy()
        labels = np.searchsorted(np.quantile(v, [0.25, 0.5, 0.75]), v)
        for label in np.unique(labels):
            z = labels == label
            pred[z] = X[z] @ np.linalg.lstsq(X[~z], y[~z], rcond=None)[0]
        res.append(metric(y, pred)["mae"])
        ix = np.argmax(abs(y - pred))
        bad.append([*[data[ix][0][k] for k in "abd"], y[ix], pred[ix]])
    return dict(
        cols=cols,
        coef=np.linalg.lstsq(X, y, rcond=None)[0].tolist(),
        mae=np.mean(res),
        blocks=res,
        worst=bad,
    )


def predict(f, m):
    return m["coef"][0] + sum(v * f[c] for c, v in zip(m["cols"], m["coef"][1:]))


def develop():
    start = time.time()
    p = Panel("model", 0, [])
    tests = []

    def trial(columns):
        try:
            r = fit(columns)
        except (AssertionError, KeyError):
            raise ValueError("选1–6个提供的变量")
        tests.append(r)
        save("dev.json", tests)
        return r

    p.add(
        "fit",
        trial,
        "带截距OLS的columns字符串数组，返回按a,b,d各自四分位连续块分别留一的MAE和最坏反例[a,b,d,真值,预测]。",
        columns=dict(type="array", items=string),
    )
    p.ask(
        "我们已经发现，仅依靠理论主导波长无法准确决定Schnakenberg 方程最终形成的斑点数量。请自主分析其数学原因，提出可能影响斑点数量的其他数学量，并尝试建立一个比现有经验公式预测能力更强、同时具有一定数学可解释性的斑点数量预测模型。请自主提出研究假设、设计实验、调用数学工具、寻找反例并验证你的预测方法。",
        "三阶段同波长11.926曾差3–6斑，旧式1.5542X，X=1600/理论波长平方。仅可用事前量。此轮不开放新PDE，只用三阶段去重低杂质经典成斑数据。自主调用fit比较3至7个简单模型，每个最多6列，列名"
        + str(list(training()[0][0]))
        + "。gap按不同平方波数，width波数宽，rate最大增长率，q=(b-a)/s，s=a+b。禁止调用experiment。",
    )
    if tests:
        best = min(tests, key=lambda r: r["mae"])
        p.ask(
            "当前分块误差最低为"
            + str(best)
            + "。请结合最坏点用theory检查机制，再自行尝试至多两个修正式，解释外推局限及适合用于筛选还是精确计数。"
        )
        best = min(tests, key=lambda r: r["mae"])
        best.update(
            mean=np.mean([v for _, v in training()]),
            n=len(training()),
            wall=time.time() - start,
        )
        save("model.json", best)
        print("LOCK", best, flush=True)


if __name__ == "__main__":
    develop()
