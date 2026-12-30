from phase6.core import *
import csv, shutil
from scipy.stats import qmc

BOXES = [
    [[0.24, 0.363], [0.72, 0.952], [41, 64]],
    [[0.105, 0.232], [0.851, 1.17], [23, 46]],
    [[0.032, 0.104], [1.18, 1.67], [23, 43]],
]


def main():
    assert not (R / "private/key.json").exists()
    old = set()
    for f in [
        "acceptance_v1/experiments.csv",
        "acceptance_v2/experiments.csv",
        "phase3/all.csv",
        "phase4/all.csv",
        "phase5/tables/search.csv",
        "phase5/tables/targets.csv",
    ]:
        old.update(
            tuple(float(x[k]) for k in "abd")
            for x in csv.DictReader(open(R.parent / f, encoding="utf-8-sig"))
        )
    for p in (R.parent / "phase5").glob("private/*/*/m.json"):
        old.add(tuple(load(p)["theta"]))
    key = {}
    for j in range(18):
        tier = j // 5 if j < 15 else j - 15
        seed = 6200000 + j
        n = f"im{j:02d}" if j < 15 else f"fine{tier}"
        opts = {} if j < 15 else dict(n=144, dt=0.025)
        z = []
        for b in range(5):
            P = qmc.scale(
                qmc.LatinHypercube(3, seed=6400000 + j * 10 + b).random(
                    10 if j < 15 else 5
                ),
                *np.array(BOXES[tier]).T,
            )
            assert not old.intersection(map(tuple, P))
            old.update(map(tuple, P))
            rows = batch(
                [
                    (f"private/{n}/{b}_{i}", p, seed, None, None, opts)
                    for i, p in enumerate(P)
                ],
                10,
            )
            for r in rows:
                if not eligible(r):
                    continue
                f = measure(Image.open(R / r["path"] / "u.png"), True)
                if (
                    r["N"] != f["count"]
                    or r["N"] not in [range(8, 12), range(13, 16), range(16, 20)][tier]
                ):
                    continue
                if (
                    f["impurity"] <= 0.1
                    and f["area_cv"] <= 0.30
                    and f["nn_cv"] <= 0.22
                    and f["circularity"] >= 0.82
                ):
                    z.append((r, f))
            if len(z) >= (2 if j < 15 else 1):
                break
        assert z, n
        r, f = max(
            z,
            key=lambda u: (
                [
                    u[1]["area"],
                    -u[1]["area"],
                    u[1]["boundary"] / u[0]["N"],
                    u[1]["nn_cv"],
                    -u[1]["nn_cv"],
                ][j % 5]
                if j < 15
                else 0
            ),
        )

        def keep(n, r, f):
            dst = R / "blind" / f"{n}.png"
            dst.parent.mkdir(exist_ok=True)
            shutil.copyfile(R / r["path"] / "u.png", dst)
            assert not Image.open(dst).info
            key[n] = dict(
                path=r["path"], theta=r["theta"], seed=seed, sha=sha(dst), f=f
            )
            print(n, f["count"], round(f["area"], 3), flush=True)

        keep(n, r, f)
        if j >= 15:
            coarse = run((f"private/twin{tier}/0", r["theta"], seed, None, None))
            assert "f" in coarse and coarse["N"] >= 2
            keep(
                f"twin{tier}",
                coarse,
                measure(Image.open(R / coarse["path"] / "u.png"), True),
            )
    assert len(set(x["sha"] for x in key.values())) == len(key)
    save("private/key.json", key)
    save("blind.json", {n: x["sha"] for n, x in key.items()})


if __name__ == "__main__":
    main()
