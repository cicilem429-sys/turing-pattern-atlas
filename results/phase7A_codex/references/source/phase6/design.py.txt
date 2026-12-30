"""Frozen candidate resources and optimization routines. No objective calls here."""

import numpy as np
from scipy.special import ndtr
from scipy.spatial.distance import cdist
from scipy.stats import qmc
from patternagent.spot_protocol import BOUNDS
from patternagent.theory import theory, growth
from phase4.predict import features, predict
from phase6.core import load

MODEL = load("../phase4/model.json")
LO, HI = np.array(BOUNDS).T
SHELL, DEG = np.unique(
    np.add.outer(np.arange(15) ** 2, np.arange(15) ** 2), return_counts=True
)
MU = SHELL * np.pi**2 / 1600


def ranked(P, K, level=2):
    a, b, d = P.T[:, :, None]
    s = a + b
    q = (b - a) / s
    B = d * q - s * s
    det = s * s - B * MU + d * MU**2
    tr = q - s * s - (1 + d) * MU
    sig = 0.5 * (tr + np.sqrt(np.maximum(0, tr * tr - 4 * det)))
    g = sig.max(1)
    good = (q[:, 0] < s[:, 0] ** 2) & (g >= 0.03)
    ids = np.where(good)[0]
    if not len(ids):
        raise ValueError("无先验候选")
    X = SHELL[sig[ids].argmax(1)] / 4
    if level == 1:
        return ids[:64], None, g[ids[:64]], 40 / np.sqrt(X[:64])
    w = np.sqrt((B / d - 2 * s / np.sqrt(d))[ids, 0])
    m = (det[ids] < 0) @ DEG
    f = dict(sqrtX=np.sqrt(X), width=w, modes=m, q=q[ids, 0], s=s[ids, 0], rate=g[ids])
    pred = predict(f, MODEL)
    order = np.argsort(abs(pred - K), kind="stable")[:64]
    return ids[order], pred[order], g[ids[order]], 8e1 / np.sqrt(4 * X[order])


def prior(t, level=2):
    r = theory(*t)
    f = features(t)
    if level == 2:
        r["predict"] = predict(f, MODEL) if f else None
    r["width"] = f.get("width")
    r["allowed"] = []
    if r["band"]:
        lo, hi = r["band"]
        r["allowed"] = [
            [i, j]
            for i in range(15)
            for j in range(15)
            if lo < (i * i + j * j) * np.pi**2 / 1600 < hi
        ]
    r["dispersion"] = [
        [float(k), float(growth(*t, k * k))] for k in np.linspace(0, 1, 11)
    ]
    return r


def normalized(z):
    return (np.array(z) - LO) / (HI - LO)


def grid(seed):
    u = np.random.default_rng(seed)
    shape = [2, 3, 4]
    off = u.random(3)
    v = (np.indices(shape).reshape(3, -1).T + off) / shape
    return (LO + (HI - LO) * u.permutation(v)).tolist()


def pool(seed, i):
    return LO + (HI - LO) * qmc.LatinHypercube(3, seed=seed + 100 * i).random(512)


def acquisition(P, rows):
    x = normalized([r["theta"] for r in rows])
    u = normalized(P)
    y = np.array([r["penalty"] for r in rows])

    def kernel(a, b):
        h = np.sqrt(5) * cdist(a, b) / 0.23
        return (1 + h + h * h / 3) * np.exp(-h)

    W = kernel(x, x) + np.eye(len(x)) * 1e-5
    cross = kernel(x, u)
    weights = np.linalg.solve(W, cross)
    mean = 0.5 + (y - 0.5) @ weights
    sd = 0.35 * np.sqrt(np.maximum(1e-10, 1 - (cross * weights).sum(axis=0)))
    imp = y.min() - mean - 0.002
    z = imp / sd
    ei = imp * ndtr(z) + sd * np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)
    return mean, sd, ei


def propose(P, rows, method, seed, focus, box=None):
    rng = np.random.default_rng(seed)
    if box is not None:
        low, high = np.asarray(box, float).T
        if not (
            low.shape == (3,) and np.all((low >= LO) & (high <= HI) & (low < high))
        ):
            raise ValueError("局部范围无效")
        if focus:
            raise ValueError("筛选池不可重映射")
        P = low + normalized(P) * (high - low)
    idx = 0
    log = {"method": method}
    if method == "random":
        idx = int(rng.integers(len(P)))
    elif method == "local" and rows:
        center = normalized(min(rows, key=lambda r: r["penalty"])["theta"])
        dest = center + rng.normal(0, 0.08, 3)
        idx = int(np.argmin(np.linalg.norm(normalized(P) - dest, axis=1)))
    elif method in ["bayes", "space", "local", "pred"]:
        if method == "pred" or not rows:
            idx = 0
        elif method == "space" or (method == "bayes" and len(rows) < 4):
            idx = int(
                cdist(normalized(P), normalized([r["theta"] for r in rows]))
                .min(1)
                .argmax()
            )
        else:
            mu, sd, ei = acquisition(P, rows)
            idx = int(ei.argmax())
            log.update(mu=mu[idx], sd=sd[idx], EI=ei[idx])
    else:
        raise ValueError("未知方法")
    return P[idx].tolist(), dict(**log, pool_index=idx, focus=focus, box=box)
