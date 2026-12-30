"""Forward-only, isolated blind target preparation. No model and no inverse queries."""

import numpy as np
from PIL import Image

from patternagent.media import dump, render
from patternagent.solver import solve
from patternagent.spot_protocol import FINAL, measure
from phase3.live import ROOT

TRUTH = ROOT / "truth"
design = [
    (0.2, 0.78, 56),
    (0.23, 0.76, 40),
    (0.18, 0.8, 50),
    (0.1, 1, 44),
    (0.2, 0.88, 22),
    (0.07, 1.2, 44),
    (0.08, 1.55, 32),
    (0.1, 1.72, 38),
    (0.04, 1.75, 31),
    (0.12, 1.48, 28),
]


def run():
    TRUTH.mkdir(exist_ok=False)
    for i, t in enumerate(design):
        p = TRUTH / str(i)
        try:
            m, x = solve(*t, **FINAL, seed=771131)
        except (ValueError, ArithmeticError) as e:
            print(i, t, str(e), flush=True)
            with (TRUTH / "fail.txt").open("a") as file:
                print(i, t, str(e), file=file)
            continue
        u = x["u"][-1]
        f = measure(u)
        m.update(features=f)
        render(p, m, x)
        if not f["flat"]:
            # Scalar concentration raster, no palette, labels, metadata or source path.
            z = np.asarray(
                Image.fromarray(u.astype("f")).resize(
                    (256, 256), Image.Resampling.BICUBIC
                )
            )
            y = Image.fromarray(
                np.rint(255 * (z - z.min()) / np.ptp(z)).astype("uint8")
            )
            y.save(p / "blind.png")
            with Image.open(p / "blind.png") as im:
                assert im.info == {}
                g = measure(im, True)
            (p / "features.json").write_text(dump(g))
        print(
            i,
            t,
            f["count"],
            round(f.get("impurity", 1), 2),
            round(f.get("circularity", 0), 2),
            m["flagged"],
            flush=True,
        )


if __name__ == "__main__":
    run()
