import numpy as np

from patternagent.theory import theory
from phase4.core import R, batch, eligible, load, measure, save


def scale():
    tasks = []
    for n in "qp":
        t = load("frozen_hold.json")[n]["B"]
        for L in [20, 30, 40, 50, 60]:
            for i in range(3):
                tasks.append(
                    (
                        f"scale/{n}/{L}/{i}",
                        t,
                        690001 + i,
                        None,
                        None,
                        dict(L=L, n=int(2.4 * L)),
                    )
                )
    data = batch(tasks, 4)
    save("scale.json", data)
    y = []
    x = []
    groups = []
    for r in data:
        if not eligible(r):
            continue
        L = r["opt"]["L"]
        w = theory(*r["theta"])["continuous_wavelength"]
        x.append(L / w)
        y.append(r["N"])
        groups.append(L)
    y = np.array(y)
    groups = np.array(groups)
    X = np.column_stack([np.square(x), x, np.ones(len(x))])
    out = []
    for f in (X[:, :1], X):
        pred = np.zeros(len(y))
        for L in np.unique(groups):
            i = groups == L
            pred[i] = f[i] @ np.linalg.lstsq(f[~i], y[~i], rcond=None)[0]
        out.append(
            dict(
                n=len(y),
                coef=np.linalg.lstsq(f, y, rcond=None)[0],
                mae=abs(y - pred).mean(),
            )
        )
    print(out)
    save("scale_fit.json", out)


def audit():
    theta = [0.1, 1.72, 38]
    tasks = [
        (f"high/f8/{i}", theta, 3200002, None, 20, o)
        for i, o in enumerate([dict(frames=121), dict(n=144), dict(dt=0.025)])
    ]
    tasks += [(f"high/new/{i}", theta, 730001 + i, None, 20) for i in range(10)]
    best = load("scan0.json")["strong"][0][:3]
    for i, t in enumerate([best, [0.025, 1.8, 19], [0.1, 0.95, 20]]):
        for T in (300, 600):
            tasks.append(
                (f"high/time/{i}/{T}", t, 710001, None, 20, dict(T=T, frames=61))
            )
    rows = batch(tasks, 4)
    for r in rows:
        if "error" in r:
            continue
        with np.load(R / r["path"] / "end.npz") as z:
            r["threshold"] = [
                measure(z["u"], offset=h)["count"] for h in (-0.05, 0, 0.05)
            ]
        print(r["path"], r["N"], r["flag"], r["hit"], r["threshold"], flush=True)
    save("high.json", rows)


if __name__ == "__main__":
    audit()
    scale()
