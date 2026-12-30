"""Generate private targets. No results from any optimizer enter the selection."""

import csv, shutil
import numpy as np
from PIL import Image
from scipy.stats import qmc
from phase5.core import R, load, save, eligible, batch, goal, sha, measure
from phase5.trial import task

BOXES = [
    [[0.24, 0.363], [0.72, 0.952], [41, 64]],
    [[0.105, 0.232], [0.851, 1.17], [23, 46]],
    [[0.032, 0.104], [1.18, 1.67], [23, 43]],
]


def main():
    old = set()
    for file in [
        "acceptance_v1/experiments.csv",
        "acceptance_v2/experiments.csv",
        "phase3/all.csv",
        "phase4/all.csv",
    ]:
        for r in csv.DictReader(open(R.parent / file)):
            old.add(tuple(float(r[k]) for k in "abd"))
    key = {}
    for tier, pair in enumerate(["uv", "wx", "yz"]):
        group = []
        for j, n in enumerate(pair):
            seed = task(1, n, 1)["seed"]
            box = np.array(BOXES[tier])
            accept = []
            for step in range(5):
                points = qmc.scale(
                    qmc.LatinHypercube(
                        3, seed=927000 + 100 * tier + 10 * j + step
                    ).random(10),
                    *box.T,
                )
                assert not old.intersection(map(tuple, points))
                rows = batch(
                    [
                        (f"private/{n}/{step}_{i}", p, seed, None, None)
                        for i, p in enumerate(points)
                    ],
                    8,
                )
                for r in rows:
                    if not eligible(r):
                        continue
                    p = R / r["path"] / "u.png"
                    f = measure(Image.open(p), True)
                    if (
                        f["count"]
                        not in [range(8, 12), range(13, 16), range(16, 20)][tier]
                        or f["count"] != r["N"]
                    ):
                        continue
                    if (
                        f["impurity"] <= 0.10
                        and f["area_cv"] <= 0.30
                        and f["nn_cv"] <= 0.22
                        and f["circularity"] >= 0.82
                    ):
                        accept.append((r, f))
                if len(accept) >= 2:
                    break
            assert accept
            group.append(accept)

        def keyfn(z):
            (_, f), (_, g) = z
            return (f["count"] == g["count"], abs(f["area"] - g["area"]))

        chosen = max([(a, b) for a in group[0] for b in group[1]], key=keyfn)
        for name, (r, f) in zip(pair, chosen):
            p = R / "blind" / (name + ".png")
            p.parent.mkdir(exist_ok=True)
            shutil.copyfile(R / r["path"] / "u.png", p)
            assert not Image.open(p).info
            key[name] = dict(
                theta=r["theta"], path=r["path"], seed=r["seed"], sha=sha(p), f=f
            )
            print(name, r["N"], round(f["area"], 2), flush=True)
    save("private/key.json", key)


if __name__ == "__main__":
    main()
