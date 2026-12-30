"""Historical data audit, independent arithmetic on each phase's archived data."""

from phase6.core import *
from phase6.design import MODEL, features, predict
from phase6.density import table
from patternagent.theory import growth
from collections import Counter
import sqlite3, csv


def read(p):
    return list(csv.DictReader(open(R.parent / p, encoding="utf-8-sig")))


def usage(p):
    with sqlite3.connect(
        "file:" + str(R.parent / p / "agent.sqlite") + "?immutable=1", uri=True
    ) as db:
        return db.execute(
            "select count(*),sum(tokens),sum(cny),sum(reserved) from usage"
        ).fetchone()


def formula():
    rng = np.random.default_rng(69901)
    err = []
    eig = []
    peak = []
    for a, b, d in rng.uniform([0.02, 0.6, 8], [0.4, 1.8, 65], (2500, 3)):
        s = a + b
        q = (b - a) / s
        F = lambda u, v: np.array([a - u + u * u * v, b - u * u * v])
        x = np.array([s, b / s**2])
        assert abs(F(*x)).max() < 1e-12
        # Complex step derivative, independent of formula implementation
        J = np.column_stack([F(*(x + 1j * 1e-20 * e)).imag / 1e-20 for e in np.eye(2)])
        err.append(abs(J - np.array([[q, s * s], [-1 - q, -s * s]])).max())
        u = rng.random()
        eig.append(
            abs(
                np.linalg.eigvals(J - np.diag([u, u * d])).real.max()
                - growth(a, b, d, u)
            )
        )
        if q < s * s and d * q - s * s > 2 * np.sqrt(d) * s:
            p = ((d + 1) * s * np.sqrt((1 + q) / d) - q - s * s) / (d - 1)
            assert 0 < p < np.sqrt(2) - 1 and growth(a, b, d, p) > 0
            mu = np.linspace(0, 1, 10001)
            peak.append(abs(mu[growth(a, b, d, mu).argmax()] - p))
    assert max(peak) < 1e-4
    return dict(n=len(err), npeak=len(peak), J=max(err), eigen=max(eig), peak=max(peak))


def main():
    a = [
        x
        for x in read("phase3/map_clean.csv")
        if x["theory"] and int(x["count"]) >= 2 and float(x["impurity"]) <= 0.1
    ]
    assert len(a) == 18
    Y = np.array([float(x["count"]) for x in a])
    X = np.array([1600 / float(x["theory"]) ** 2 for x in a])
    al = X @ Y / (X @ X)
    v3 = dict(
        alpha=al,
        loo=np.mean(abs((X @ Y - X * Y) / (X @ X - X * X) * X - Y)),
        n=len(a),
        registered=len(load("../phase3/all.json")),
        files=len(list((R.parent / "phase3").rglob("fields.npz"))),
    )
    h3 = []
    for x in load("../phase3/summary.json"):
        rows = [
            q
            for q in load("../phase3/all.json") + load("../phase3/extra.json")
            if q["name"] == x["name"] and q["role"] == "holdout"
        ]
        assert len(rows) == 5
        y = [r["loss"] for r in rows]
        risk = np.mean(y) + 0.5 * np.std(y)
        assert abs(risk - x["risk"]) < 1e-10
        h3.append([x["name"], x["count"], sum(r["qualified"] for r in rows), risk])
    v3["hold"] = h3
    z = load("../phase4/test.json")
    test = []
    for row in z:
        r = load("../phase4/" + row["path"] + "/m.json")
        f = features(r["theta"])
        if eligible(r) and f:
            assert (
                measure(np.load(R.parent / "phase4" / row["path"] / "end.npz")["u"])
                == r["f"]
            )
            test.append(
                dict(
                    path=r["path"],
                    N=r["N"],
                    old=1.5542 * f["X"],
                    new=predict(f, MODEL),
                    wave=40 / np.sqrt(f["X"]),
                )
            )
    table("predict4", test)
    hit = {}
    for name in "qtspxr":
        hit[name] = {}
        for l in "ABC":
            ys = [load(f"../phase4/hold/{name}/{l}/{i}/m.json") for i in range(10)]
            ss = stats(ys)
            assert (
                abs(load("../phase4/hold_stats.json")[name][l]["risk"] - ss["risk"])
                < 1e-10
            )
            hit[name][l] = [ss["hits"], ss["risk"]]
    v4 = dict(
        n=len(z),
        eligible=len(test),
        all=len(read("phase4/all.csv")),
        mae=[np.mean([abs(x[k] - x["N"]) for x in test]) for k in ["old", "new"]],
        hold=hit,
        old=[
            sum(x["hit"] for x in load("../phase4/old.json") if name in x["path"])
            for name in ["k7", "m2", "f8"]
        ],
    )
    methods = {}
    for m in range(1, 8):
        vals = []
        n = 0
        for c in load("../phase5/lock.json"):
            if c["method"] != m:
                continue
            p = R.parent / "phase5/runs" / c["name"] / "final.json"
            assert sha(p) == c["hash"]
            rows = load(p)["rows"]
            n += len(rows)
            x = rows[c["index"] - 1]
            assert x["theta"] == c["theta"]
            a = [load(f"../phase5/hold/{c['name']}/{j}/m.json") for j in range(5)]
            u = stats(a)
            vals.append((c["t"], [x["loss"], x["hit"], u["risk"], u["hits"] / 5]))
        y = np.mean(
            [
                np.mean([v for k, v in vals if k == t], axis=0)
                for t in sorted(set(k for k, v in vals))
            ],
            axis=0,
        )
        if m < 7:
            row = next(
                q
                for q in read("phase5/tables/summary.csv")
                if q["group"] == "all" and int(q["m"]) == m
            )
            assert np.allclose(
                y,
                [float(row[k]) for k in ["loss", "hit", "risk", "hold_hit"]],
                atol=1e-12,
                rtol=0,
            )
        methods[str(m)] = dict(n=n, y=y)
    audits = {}
    for f in [
        "acceptance_v1/field_files.sha256",
        "acceptance_v2/audit.sha256",
        "acceptance_v2/v1.sha256",
        "acceptance_v2/extra_files.sha256",
        "acceptance_v2/field_files.sha256",
        "phase3/checks/files.sha256",
        "phase4/archive/files.sha256",
        "phase5/archive/files.sha256",
    ]:
        ls = (R.parent / f).read_text().splitlines()
        bad = []
        for line in ls:
            h, p = line.split(maxsplit=1)
            if not (R.parent / p).is_file() or sha(R.parent / p) != h:
                bad.append(p)
        audits[f] = [len(ls), bad]
    result = dict(
        api={p: usage(p) for p in ["results", "phase3/data", "phase4/db", "phase5/db"]},
        calc=formula(),
        phase3=v3,
        phase4=v4,
        phase5=methods,
        hashes=audits,
    )
    save("history.json", result)
    print(dump(result)[:720])


if __name__ == "__main__":
    main()
