"""Bounded search. GP posterior with fixed RBF kernel and expected improvement."""

import numpy as np
from scipy.spatial.distance import cdist
from scipy.special import ndtr

from .theory import theory


def suggest(method, bounds, k, seed, past, prior=False, wavelength=None):
    rng = np.random.default_rng(seed)
    lo, hi = np.array(bounds).T
    if np.any(hi <= lo):
        raise ValueError("上下界顺序错误")
    if method == "grid":
        n = int(np.ceil((k * (5 if prior else 1)) ** (1 / 3)))
        pool = np.array(np.meshgrid(*[np.linspace(0, 1, n)] * 3)).reshape(3, -1).T
        rng.shuffle(pool)
    else:
        pool = rng.random((max(128, k * 16), 3))
    if method == "local" and past:
        center = (np.array(min(past, key=lambda item: item[1])[0]) - lo) / (hi - lo)
        pool = np.clip(center + rng.normal(0, 0.13, pool.shape), 0, 1)
    pool = lo + pool * (hi - lo)
    if prior:
        valid = []
        for x in pool:
            r = theory(*x)
            if r["turing"]:
                dist = (
                    abs(r["dominant"]["wavelength"] - wavelength) if wavelength else 0
                )
                valid.append((dist, x))
        pool = np.array([x for _, x in sorted(valid, key=lambda v: v[0])])
        if not len(pool):
            raise ValueError("候选池无符合先验的模态，调整范围")
        if wavelength:
            pool = pool[: max(k, len(pool) // 4)]
    if method == "bayes" and len(past) >= 2:
        X, y = zip(*past)
        X = (np.array(X) - lo) / (hi - lo)
        z = (pool - lo) / (hi - lo)

        def kernel(a, b):
            return np.exp(-cdist(a, b, "sqeuclidean") / (2 * 0.25**2))

        K = kernel(X, X) + np.eye(len(X)) * 1e-5
        cross = kernel(X, z)
        weights = np.linalg.solve(K, cross)
        mean = 0.5 + (np.array(y) - 0.5) @ weights
        sd = np.sqrt(np.maximum(1e-12, 1 - (weights * cross).sum(axis=0)))
        gain = min(y) - mean
        t = gain / sd
        ei = gain * ndtr(t) + sd * np.exp(-0.5 * t * t) / np.sqrt(2 * np.pi)
        return pool[np.argmax(ei)].tolist()
    if method == "grid" and len(past) >= len(pool):
        raise ValueError("网格候选已耗尽")
    return pool[len(past) if method == "grid" else 0].tolist()
