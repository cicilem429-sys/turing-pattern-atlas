"""Independent postprocessing only. All five originals read by path."""

import csv
import numpy as np
from scipy.fft import dctn
from skimage.measure import regionprops
from patternagent.spot_protocol import measure, objects
from patternagent.theory import theory, growth
from phase6.core import R, load, save, gray
from phase6.high import ORIG
from PIL import Image


def table(n, rows):
    p = R / "tables"
    p.mkdir(exist_ok=True)
    if not rows:
        return
    with (p / (n + ".csv")).open("w", encoding="utf-8-sig") as f:
        w = csv.DictWriter(
            f, list(dict.fromkeys(k for x in rows for k in x)), lineterminator="\n"
        )
        w.writeheader()
        w.writerows(rows)


def regular(r):
    f = r.get("f", {})
    return bool(
        not r["flag"]
        and r["N"] >= 2
        and f["impurity"] <= 0.10
        and f["area_cv"] <= 0.30
        and f["nn_cv"] <= 0.22
        and f["circularity"] >= 0.82
    )


def count(f):
    return {
        k: f.get(k)
        for k in [
            "count",
            "circularity",
            "area",
            "area_cv",
            "nn_cv",
            "nn",
            "boundary",
            "impurity",
            "fraction",
        ]
    }


def info(r):
    return dict(
        path=r["path"],
        N=r["N"],
        seed=r["seed"],
        gate=int(r["hit"]),
        loss=r["loss"],
        flag=int(r["flag"]),
        steady=r.get("steady"),
        res=r.get("res"),
        regular=int(regular(r)),
        mixed=int(not r["flag"] and r["N"] >= 2 and r["f"]["impurity"] > 0.1),
        **count(r.get("f", {})),
    )


def process():
    trials = []
    sensitivity = []
    evolution = []
    summary = []
    for h, p in enumerate(ORIG):
        folder = R / "high" / f"h{h}"
        orig = load(p + "/m.json")
        rows = [load(folder / f"g{j}/m.json") for j in range(7)]
        assert rows[0]["f"] == orig["f"]
        same = np.array_equal(
            np.load(R / p / "end.npz")["u"], np.load(folder / "g0/end.npz")["u"]
        )
        th = theory(*orig["theta"])
        for j, r in enumerate(rows):
            assert r["seed"] == orig["seed"] and r["theta"] == orig["theta"]
            data = np.load(R / r["path"] / "end.npz")
            u = data["u"]
            f = measure(u)
            assert f == r["f"]
            a = np.array(
                Image.fromarray(u.astype("f")).resize(
                    (256, 256), Image.Resampling.BICUBIC
                ),
                float,
            )
            spots, labs, _, _ = objects(a)
            orig_count = sum(
                1
                for q in regionprops(labs)
                if q.area >= 12
                and not any(q.bbox[k] == 0 and q.bbox[k + 2] == 256 for k in (0, 1))
                and q.eccentricity < 0.92
                and 4 * np.pi * q.area / q.perimeter_crofton**2 >= 0.55
            )
            offsets = [
                measure(u, offset=o)["count"] for o in [-0.05, -0.02, 0, 0.02, 0.05]
            ]
            sensitivity.append(
                dict(
                    h=h,
                    level=j,
                    **r["opt"],
                    **info(r),
                    noMirror=orig_count,
                    interior=f["count"] - f["boundary"],
                    minus5=offsets[0],
                    minus2=offsets[1],
                    plus2=offsets[3],
                    plus5=offsets[4],
                )
            )
        sr = [load(folder / f"seed{j:02d}/m.json") for j in range(20)]
        for r in sr:
            trials.append(dict(h=h, **info(r)))
        ys = [r["N"] for r in sr if not r["flag"]]
        assert ys
        last = load(folder / "long/m.json")
        with np.load(folder / "long/fields.npz") as data:
            ts = data["t"]
            fields = data["u"]
            for t, u in zip(ts, fields):
                evolution.append(dict(h=h, T=t, **count(measure(u))))
            timeline = [
                measure(fields[ts == t][0])["count"] for t in [300, 600, 900, 1200]
            ]
            assert timeline[0] == orig["N"]
        # Spectrum of initial disturbance, same coefficient distribution in each cell
        from patternagent.solver import initial

        sids = [orig["seed"]] + [r["seed"] for r in sr]
        modes = np.add.outer(np.arange(16) ** 2, np.arange(16) ** 2)
        sig = growth(*orig["theta"], modes * np.pi**2 / 1600)
        peak = modes == modes.flat[np.argmax(sig)]

        # DCT projections of initial u only, diagnostic, no fit
        def energy(seed):
            c = dctn(initial(*orig["theta"][:2], 96, seed)[0], norm="ortho")[:16, :16]
            c[0, 0] = 0
            return (c[peak] ** 2).sum() / (c**2).sum()

        energies = [energy(s) for s in sids]
        for i, z in enumerate(trials[-20:]):
            z["energy"] = energies[i + 1]
        summary.append(
            dict(
                h=h,
                origin=p,
                seed=orig["seed"],
                theta=orig["theta"],
                same=same,
                N=orig["N"],
                counts=[r["N"] for r in rows],
                flags=[r["flag"] for r in rows],
                threshold=[
                    sensitivity[-7][k]
                    for k in ["minus5", "minus2", "N", "plus2", "plus5"]
                ],
                noMirror=sensitivity[-7]["noMirror"],
                boundary=orig["f"]["boundary"],
                timeline=timeline,
                steady1200=last["steady"],
                res1200=last["res"],
                turing=th["turing"],
                band=th["band"],
                modes=th["modes"],
                dominant=th["dominant"],
                Nmean=np.mean(ys),
                Nsd=np.std(ys),
                min=min(ys),
                max=max(ys),
                exact20=ys.count(20),
                exact22=ys.count(22),
                sample=[r["N"] for r in sr],
                energy=energies[0],
                **{
                    k: sum(q[k] for q in trials[-20:])
                    for k in ["regular", "mixed", "gate", "flag", "steady"]
                },
            )
        )
    save("high.json", summary)
    for n, x in [
        ("density", trials),
        ("sensitivity", sensitivity),
        ("evolution", evolution),
        ("high", summary),
    ]:
        table(n, x)


if __name__ == "__main__":
    process()
