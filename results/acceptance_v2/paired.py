"""Independent post-audit, not an Agent tool call. Freeze both candidates before running."""

import json
from pathlib import Path

import numpy as np

from patternagent import Agent
from patternagent.evidence import stats, verify
from patternagent.features import features
from patternagent.goals import evaluate, theta
from patternagent.media import dump, render
from patternagent.solver import solve


def run():
    db = Agent().db
    sid = "6e029f8631f84d93"
    base = Path(__file__).parent / "paired"
    base.mkdir(exist_ok=False)
    ids = ["5e483018624a476e", "0deaa6318d284048"]
    candidates = [verify(db, sid, i) for i in ids]
    g = candidates[0]["objective"]
    assert all(m["objective"] == g for m in candidates)
    seeds = list(range(300000000, 300000005))
    assert not set(seeds).intersection(
        r["data"]["config"]["seed"] for r in db.experiments(sid)
    )
    (base / "frozen.json").write_text(dump(dict(ids=ids, seeds=seeds, goal=g)))
    samples = []
    for candidate in candidates:
        ms = []
        for s in seeds:
            m, x = solve(
                *theta(candidate), **g["final"], seed=s, steady_tol=g["steady_tol"]
            )
            f = features(x["u"][-1])
            m.update(
                objective=g,
                features=f,
                score=evaluate(f, g),
                source="independent audit",
                parent=candidate["id"],
            )
            render(base / candidate["id"] / str(s), m, x)
            ms.append(m)
        samples.append(ms)
    assert not any(m["flagged"] for ms in samples for m in ms)
    delta = np.array(
        [b["score"]["loss"] - a["score"]["loss"] for a, b in zip(*samples)]
    )
    result = dict(
        summary=[stats(ms, g) for ms in samples],
        differences=delta.tolist(),
        mean_delta=float(delta.mean()),
    )
    print(result)
    (base / "summary.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()
