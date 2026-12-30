"""Post hoc transport of the map's coefficient to disjoint parameter triples."""

import json

import numpy as np
from scipy.stats import spearmanr

from phase3.analyse import ROOT, load, write


def main():
    def key(r):
        return r["a"], r["b"], r["d"]

    def usable(r):
        return r["theory"] and r["count"] >= 2 and r["impurity"] <= 0.1

    pts = [r for r in load("all.json") if r["role"] == "search" and not r["flagged"]]
    seen = {key(r): r for r in pts if r["name"] == "map"}
    train = [r for r in seen.values() if usable(r)]
    other = {key(r): r for r in pts if r["name"] != "map" and key(r) not in seen}
    x, y = np.array([(r["cells"], r["count"]) for r in train]).T
    alpha = x @ y / (x @ x)
    assert np.isclose(alpha, load("wave.json")["alpha"])
    test = [
        dict(**r, pred=alpha * r["cells"], error=alpha * r["cells"] - r["count"])
        for r in other.values()
        if usable(r)
    ]
    write("transfer", test)

    def score(t):
        n = np.array([r["count"] for r in t])
        pred = np.array([r["pred"] for r in t])
        return dict(
            n=len(t),
            mae=float(abs(pred - n).mean()),
            bias=float((pred - n).mean()),
            constant=float(abs(y.mean() - n).mean()),
            rho=float(spearmanr([r["theory"] for r in t], n).statistic),
        )

    d = dict(
        training_mean=y.mean(),
        unique=len(other),
        all=score(test),
        above_train=sum(r["cells"] > float(x.max()) for r in test),
        max_train_x=x.max(),
    )
    d["fraction_sensitivity"] = {}
    for name in "ABCDE":
        s = [r for r in pts if r["name"] == name and r["fraction"] is not None]
        d["fraction_sensitivity"][name] = [
            min(s, key=lambda r: r["loss"] + w * abs(r["fraction"] - 0.24))["id"]
            for w in [0, 0.1]
        ]
    print(d)
    (ROOT / "transfer.json").write_text(json.dumps(d, indent=2) + "\n")


if __name__ == "__main__":
    main()
