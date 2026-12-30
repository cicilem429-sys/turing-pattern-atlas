"""Reproducible experiments, no network or LLM."""

from pathlib import Path

import numpy as np
from scipy.fft import dctn

from patternagent.media import dump, render
from patternagent.solver import solve

root = Path("results/validation")
report = {}
for d in (1, 10):
    m, x = solve(d=d, n=96, seed=42, T=400, frames=81)
    ix = (x["t"] >= 10) & (x["t"] <= 50)
    amps = np.abs(dctn(x["u"], axes=(-2, -1), norm="ortho")[:, 4, 6])
    m["mode46_fit"] = np.polyfit(x["t"][ix], np.log(amps[ix]), 1)[0]
    render(root / f"d{d}", m, x)
    report[f"d{d}"] = m
    print(d, m["std"], m["mode46_fit"], flush=True)
assert report["d1"]["std"] < 1e-10 and report["d10"]["std"] > 0.1
assert (
    abs(report["d10"]["mode46_fit"] - report["d10"]["theory"]["dominant"]["rate"])
    < 0.005
)


def compare(configs):
    sols = []
    for n, dt in configs:
        m, x = solve(n=n, dt=dt, seed=42, T=60, frames=2)
        p = root / f"n{n}-dt{dt}"
        p.mkdir(exist_ok=True, parents=True)
        np.savez_compressed(p / "fields.npz", **x, config=dump(m["config"]))
        sols.append(dctn(x["u"][-1], norm="ortho")[:32, :32] / n)
    diffs = [float(np.linalg.norm(a - b)) for a, b in zip(sols, sols[1:])]
    assert diffs[1] < diffs[0]
    return dict(configs=configs, diffs=diffs, order=np.log2(diffs[0] / diffs[1]))


report["grid"] = compare([(48, 0.025), (96, 0.025), (192, 0.025)])
report["time"] = compare([(96, 0.1), (96, 0.05), (96, 0.025)])
print(report["grid"], report["time"])
(root / "validation.json").write_text(dump(report))
