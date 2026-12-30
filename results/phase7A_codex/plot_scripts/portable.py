"""Offline, portable cross-check from flat tables. NumPy is the only dependency."""

from statistics7 import load, save
from pathlib import Path
import numpy as np, json, collections

P = Path(__file__).resolve().parents[1]


def main():
    train = load("development")
    M = json.loads((P / "references/model.json").read_text())
    X = np.array([[1] + [float(r[k]) for k in M["cols"]] for r in train])
    y = np.array([int(r["N"]) for r in train])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    assert np.allclose(b, M["coef"], atol=1e-10, rtol=0)
    folds = []
    for k in ["a", "b", "d"]:
        v = np.array([float(r[k]) for r in train])
        labels = np.searchsorted(np.quantile(v, [0.25, 0.5, 0.75]), v)
        hat = np.zeros(len(y))
        for i in set(labels):
            z = labels == i
            hat[z] = X[z] @ np.linalg.lstsq(X[~z], y[~z], rcond=None)[0]
        folds.append(abs(y - hat).mean())
    assert np.allclose(folds, M["blocks"])
    a = [
        r
        for r in load("area3")
        if r["theory"] and int(r["count"]) >= 2 and float(r["impurity"]) <= 0.1
    ]
    x = np.array([1600 / float(r["theory"]) ** 2 for r in a])
    N = np.array([int(r["count"]) for r in a])
    alpha = x @ N / (x @ x)
    loo = np.mean(abs(N - x * (x @ N - x * N) / (x @ x - x * x)))
    assert len(x) == 18 and np.isclose(loo, 1.57966418849)
    tests = load("test120")
    assert len(tests) == 120
    A = np.array([json.loads(r["theta"]) for r in tests])
    assert len(set(map(tuple, A))) == 60
    assert all(
        np.array_equal(row, t)
        for row, t in zip(
            A[::2],
            json.loads((P / "references/frozen_test.json").read_text())["points"],
            strict=True,
        )
    )
    errors = []
    for row, (a, b, d) in zip(tests, A):
        s = a + b
        q = (b - a) / s
        B = d * q - s * s
        J = np.array([[q, s * s], [-1 - q, -s * s]])
        mu = (
            np.add.outer(np.arange(16) ** 2, np.arange(16) ** 2) * np.pi**2 / 1600
        ).ravel()
        rates = np.linalg.eigvals(J - mu[:, None, None] * np.diag([1, d])).real.max(1)
        ok = q < s * s and rates.max() > 0
        assert ok == (row["classic"] == "True")
        if not ok:
            continue
        W = np.sqrt(B / d - 2 * s / np.sqrt(d))
        feat = [
            1,
            20 * np.sqrt(mu[rates.argmax()]) / np.pi,
            W,
            max(rates),
            q,
            s,
            sum(rates > 0),
        ]
        assert abs(np.dot(feat, M["coef"]) - float(row["new"])) < 1e-9
        if row["include"] == "True":
            errors.append(
                [
                    int(row["N"]),
                    M["mean"],
                    feat[1] ** 2,
                    1.5542 * feat[1] ** 2,
                    np.dot(feat, M["coef"]),
                ]
            )
    A = np.array(errors)
    assert len(A) == 56
    score = []
    for i, name in enumerate(["mean", "area", "old", "new"], 1):
        err = A[:, i] - A[:, 0]
        score.append(
            dict(
                method=name,
                n=len(err),
                MAE=abs(err).mean(),
                RMSE=np.sqrt(np.mean(err**2)),
                R2=1 - err.var() / A[:, 0].var() - err.mean() ** 2 / A[:, 0].var(),
            )
        )
    save("prediction_metrics", score)
    trials = collections.defaultdict(list)
    hold = collections.defaultdict(list)
    for r in load("trials"):
        trials[r["name"]].append(r)
    for r in load("hold"):
        hold[r["name"]].append(float(r["loss"]))
    jobs = load("jobs")
    for r in jobs:
        n = r["name"]
        v = trials[n]
        assert len(v) == int(r["n"])
        if r["index"]:
            t = v[int(r["index"]) - 1]
            assert t["flag"] == "0" and all(
                r[k] == t[k] for k in ["N", "theta", "hit", "loss"]
            )
            assert (
                len(hold[n]) == 5
                and abs(float(r["risk"]) - np.mean(hold[n]) - 0.5 * np.std(hold[n]))
                < 1e-12
            )
        else:
            assert float(r["loss"]) == 1 and not hold[n]
        gate = min(
            [t for t in v if t["flag"] == "0"],
            key=lambda t: (-int(t["hit"]), float(t["loss"])),
            default={"loss": 1},
        )
        assert float(gate["loss"]) == float(r["gate"])
    print("alpha, LOO, folds, jobs", alpha, loo, folds, len(jobs))


if __name__ == "__main__":
    main()
