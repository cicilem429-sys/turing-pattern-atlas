"""Portable audit. Uses compact tables only."""

from pathlib import Path
import csv, itertools
import numpy as np

P = Path(__file__).resolve().parents[1] / "tables"


def load(n):
    return list(csv.DictReader((P / (n + ".csv")).open(encoding="utf-8-sig")))


def save(n, rows):
    with (P / (n + ".csv")).open("w") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    a = load("jobs")
    idx = {(r["suite"], r["method"], int(r["j"]), int(r["rep"])): r for r in a}
    assert len(idx) == 549
    summary = []
    diff = []
    detail = []
    for s, m in sorted(set(k[:2] for k in idx)):
        z = [r for r in a if r["suite"] == s and r["method"] == m]
        by = lambda k: [
            np.mean([float(r[k]) for r in z if r["j"] == j and r[k]])
            for j in sorted(set(r["j"] for r in z))
            if any(r[k] for r in z if r["j"] == j)
        ]
        summary.append(
            dict(
                suite=s,
                method=m,
                n=len(z),
                targets=len(by("loss")),
                failed=sum(int(x["fail"]) for x in z),
                loss=np.mean(by("loss")),
                sd=np.std(by("loss"), ddof=1),
                hit=sum(int(x["hit"]) for x in z),
                exact=sum(int(x["exact"]) for x in z),
                risk=np.mean(by("risk")),
                hold=np.mean(by("hold_hit")),
                ssim=np.mean(by("ssim")) if by("ssim") else "",
                recovered=sum(bool(x["param"]) and float(x["param"]) <= 0.1 for x in z),
                steady=sum(int(x["steady"]) for x in z),
            )
        )
    save("groups", summary)
    for rule in ["penalty", "paired", "common"]:
        for s, pairs in [
            ("primary", "B2-B1 A2-A1 A1-A0 B1-B0 B2-A2 B0-A0 B1-A1"),
            ("strict", "S3-S2 S3-S1 S2-S1"),
            ("count", "B2-B1 A2-A1 A1-A0 B1-B0 B2-A2 B0-A0"),
            ("unknown", "A2-A2 B2-B2"),
            ("fine", "A2-A2 B2-B2"),
        ]:
            for pair in pairs.split():
                left, right = pair.split("-")
                t = {"unknown": "primary", "fine": "twin"}.get(s, s)
                data = []
                n = 0
                for j in sorted(set(k[2] for k in idx if k[0] == s)):
                    per = []
                    for r in range(1, 4):
                        u, v = idx[s, left, j, r], idx[t, right, j, r]
                        if rule == "paired" and "1" in [u["fail"], v["fail"]]:
                            continue
                        k = "gate" if rule == "common" else "loss"
                        per.append([float(u[k]), float(v[k])])
                    if not per:
                        continue
                    n += len(per)
                    data.append(np.mean(per, 0))
                    detail.append(
                        dict(
                            rule=rule,
                            suite=s,
                            contrast=pair,
                            j=j,
                            pairs=len(per),
                            delta=data[-1][0] - data[-1][1],
                        )
                    )
                x, y = np.array(data).T
                d = x - y
                N = len(d)
                boot = d[
                    np.random.default_rng(6810213).integers(N, size=(20000, N))
                ].mean(1)
                signs = 1 - 2 * ((np.arange(2**N)[:, None] >> np.arange(N)) & 1)
                p = np.mean(abs(signs @ d) >= abs(d.sum()) - 1e-12)
                diff.append(
                    dict(
                        rule=rule,
                        suite=s,
                        contrast=pair,
                        n=n,
                        targets=N,
                        left=x.mean(),
                        right=y.mean(),
                        sdL=x.std(ddof=1),
                        sdR=y.std(ddof=1),
                        delta=d.mean(),
                        sdD=d.std(ddof=1),
                        lo=np.quantile(boot, 0.025),
                        hi=np.quantile(boot, 0.975),
                        p=p,
                        holm="",
                    )
                )
        z = sorted(
            [
                r
                for r in diff
                if r["rule"] == rule
                and (r["suite"], r["contrast"])
                in [("primary", "B2-B1"), ("strict", "S3-S2")]
            ],
            key=lambda r: r["p"],
        )
        z[0]["holm"] = min(1, 2 * z[0]["p"])
        z[1]["holm"] = max(z[0]["holm"], z[1]["p"])
        for v in z:
            print(
                v["rule"],
                v["contrast"],
                v["n"],
                *[
                    round(v[k], 6)
                    for k in "left right sdL sdR delta sdD lo hi p holm".split()
                ],
            )
    save("contrasts", diff)
    save("target_pairs", detail)
    dev = load("development")
    cols = "sqrtX width rate q s modes".split()
    X = np.array([[1] + [float(r[k]) for k in cols] for r in dev])
    Y = np.array([float(r["N"]) for r in dev])
    b = np.linalg.lstsq(X, Y, rcond=None)[0]
    H = np.diag(X @ np.linalg.pinv(X))
    print("train/loo", np.mean(abs(X @ b - Y)), np.mean(abs((X @ b - Y) / (1 - H))))
    test = [r for r in load("test120") if r["include"] == "True"]
    obs = np.array([float(r["N"]) for r in test])
    pred = np.array([[1] + [float(r[k]) for k in cols] for r in test]) @ b
    assert np.allclose(pred, [float(r["new"]) for r in test])
    old = np.array([float(r["old"]) for r in test])
    print(
        "errors",
        len(test),
        np.mean(abs(old - obs)),
        np.mean(abs(pred - obs)),
        1 - np.sum(abs(pred - obs)) / np.sum(abs(old - obs)),
    )


if __name__ == "__main__":
    main()
