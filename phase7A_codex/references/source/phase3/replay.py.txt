"""Offline re-solve selected experiments with exact stored configurations, without DB edits."""

import json
import sys

import numpy as np

from patternagent.goals import evaluate
from patternagent.solver import solve
from patternagent.spot_protocol import measure
from phase3.live import ROOT


def replay(path):
    folder = ROOT / path
    m = json.loads((folder / "result.json").read_text())
    cfg = m["config"].copy()
    t0 = cfg.pop("initial_T")
    if t0 != cfg["T"]:
        cfg.update(T=t0, extend_to=cfg["T"])
    meta, fields = solve(**cfg)
    error = {}
    with np.load(folder / "fields.npz") as z:
        for k, arr in fields.items():
            error[k] = float(np.max(np.abs(z[k] - arr)))
            np.testing.assert_allclose(z[k], arr, atol=1e-9, rtol=1e-8)
    assert meta["flagged"] == m["flagged"] and meta["steady"] == m["steady"]
    f = measure(fields["u"][-1])
    if "features" in m:
        assert m["features"]["count"] == f["count"]
    if "score" in m:
        score = evaluate(f, m["objective"])
        np.testing.assert_allclose(score["loss"], m["score"]["loss"], atol=1e-9)
    print(path, f["count"], error, flush=True)


if __name__ == "__main__":
    targets = sys.argv[1:] or [
        x["path"] for x in json.loads((ROOT / "summary.json").read_text())
    ]
    for p in targets:
        replay(p)
