"""Numerical replay of one archived field without writing to the experiment tree."""

import sys

import numpy as np

from phase4.core import R, load, measure, solve


def replay(key):
    d = R / key
    r = load(d / "m.json")
    meta = load(d / "meta.json")
    config = meta["config"].copy()
    config.pop("initial_T")
    m, z = solve(**config)
    with np.load(d / "end.npz") as u:
        for v in ("u", "v"):
            np.testing.assert_allclose(u[v], z[v][-1], atol=1e-9, rtol=1e-8)
    assert measure(z["u"][-1])["count"] == r["N"] and m["flagged"] == r["flag"]
    print(key, r["N"], "OK")


if __name__ == "__main__":
    for name in sys.argv[1:] or [
        "high/f8/0",
        "scale/p/50/0",
        load("locks/Bx.json")["selected"]["rows"][0]["path"],
    ]:
        replay(name)
