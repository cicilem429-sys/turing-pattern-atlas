"""Independent paired evaluation after locking all models."""

import numpy as np

from phase4.core import R, batch, load, save, stats
from phase4.robust import names


def compare(a, b):
    rng = np.random.default_rng(661)
    x, y = [np.array([r["loss"] for r in g]) for g in (a, b)]

    def risk(x):
        return x.mean(axis=-1) + 0.5 * x.std(axis=-1)

    ix = rng.integers(0, len(x), (5000, len(x)))
    return dict(
        mean=(x - y).mean(),
        interval=np.percentile((x - y)[ix].mean(axis=1), [2.5, 97.5]),
        risk=risk(x) - risk(y),
        riskCI=np.percentile(risk(x[ix]) - risk(y[ix]), [2.5, 97.5]),
        wins=int(sum(x < y)),
    )


def main():
    conf = {
        n: dict(
            A=load("private/key.json")[n]["theta"],
            **{m: load(f"locks/{m}{n}.json")["selected"]["theta"] for m in "BC"},
        )
        for n in names
    }
    for n in names:
        c = load(f"locks/C{n}.json")
        if c["plain"]["index"] != c["selected"]["index"]:
            conf[n]["D"] = c["plain"]["theta"]
    if (R / "frozen_hold.json").exists():
        assert load("frozen_hold.json") == conf
    else:
        save("frozen_hold.json", conf)
    for tag, start, num in [("verify", 640001, 2), ("hold", 650001, 10)]:
        rows = batch(
            [
                (f"{tag}/{n}/{m}/{i}", t, start + i, f"blind/{n}.png", None)
                for n, d in conf.items()
                for m, t in d.items()
                for i in range(num)
            ],
            5,
        )
        save(tag + ".json", rows)
        out = {}
        for n, d in conf.items():
            z = {
                m: [r for r in rows if r["path"].startswith(f"{tag}/{n}/{m}/")]
                for m in d
            }
            out[n] = {m: stats(v) for m, v in z.items()}
            for u, v in ["CA", "BA", "CB"] + (["CD"] if "D" in d else []):
                out[n][u + v] = compare(z[u], z[v])
            print(
                tag,
                n,
                [(m, out[n][m]["hits"], round(out[n][m]["risk"], 4)) for m in d],
                flush=True,
            )
        save(tag + "_stats.json", out)


if __name__ == "__main__":
    main()
