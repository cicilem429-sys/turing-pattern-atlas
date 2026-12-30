from collections import Counter

import numpy as np
from scipy.stats import qmc

from patternagent.spot_protocol import BOUNDS
from phase4.core import R, batch, eligible, load, save, sha
from phase4.predict import features, metric, predict

if __name__ == "__main__":
    m = load("model.json")
    pts = qmc.scale(qmc.LatinHypercube(3, seed=670100).random(60), *np.array(BOUNDS).T)
    assert not {tuple(t) for t in pts} & {
        (r["a"], r["b"], r["d"]) for r in load("../phase3/all.json")
    }
    save("frozen_test.json", dict(hash=sha(R / "model.json"), points=pts))
    rows = batch(
        [
            (f"test/{i}/{s}", t, 670101 + s, None, None)
            for i, t in enumerate(pts)
            for s in range(2)
        ],
        4,
    )
    for r in rows:
        f = features(r["theta"])
        r["features"] = f
        r["form"] = eligible(r)
        if f:
            r["pred"] = [m["mean"], f["X"], 1.5542 * f["X"], predict(f, m)]
    save("test.json", rows)
    ok = [r for r in rows if r["form"] and r["features"]]
    result = dict(
        all=len(rows),
        classic=sum(bool(r["features"]) for r in rows),
        flag=sum(r["flag"] for r in rows),
        form=sum(r["form"] for r in rows),
        n=len(ok),
        unique=len(set(tuple(r["theta"]) for r in ok)),
    )
    for z in [0, 0.03]:
        result[str(z)] = dict(
            Counter(
                ("P" if r["features"].get("rate", -1) > z else "N")
                + ("Y" if r["form"] else "N")
                for r in rows
            )
        )
    for label, lo, hi in [
        ("total", 1, 100),
        ("low", 1, 11),
        ("med", 12, 16),
        ("high", 17, 100),
    ]:
        t = [r for r in ok if lo <= r["N"] <= hi]
        if t:
            result[label] = [
                metric(np.array([r["N"] for r in t]), p)
                for p in np.array([r["pred"] for r in t]).T
            ]
    save("test_metrics.json", result)
    print(str(result)[:600])
