"""Independent verification of a failed final submission, never promoted to Agent completion."""

import json
import re

from patternagent.evidence import verify
from patternagent.goals import evaluate, extract, theta
from patternagent.media import render
from patternagent.solver import solve
from phase3.live import ROOT, agent, records


def run():
    db = agent().db
    j = records("m2")[0]
    assert j["state"] == "partial"
    proposals = [
        re.search(
            r'"candidate"\s*:\s*"([a-f0-9]{16})"', x["data"]["message"]["content"]
        )[1]
        for x in db.events(j["job"])
        if x["kind"] == "response" and x["data"]["finish"] == "stop"
    ]
    assert len(proposals) == 3 and len(set(proposals)) == 1
    candidate = verify(db, j["sid"], proposals[0], j["job"])
    g = candidate["objective"]
    out = ROOT / "supplement"
    out.mkdir(exist_ok=False)
    (out / "selection.json").write_text(json.dumps(proposals))
    seeds = g["seeds"]["validation"]
    plan = (
        [("validation", s, {}) for s in seeds]
        + [("grid", seeds[0], dict(n=144)), ("time", seeds[0], dict(dt=0.025))]
        + [("holdout", s, {}) for s in range(3200000, 3200005)]
    )
    for role, seed, override in plan:
        cfg = dict(g["final"], **override)
        m, x = solve(*theta(candidate), **cfg, seed=seed)
        f = extract(x["u"][-1], g)
        m.update(
            parent=candidate["id"],
            source="independent check after partial",
            role=role,
            objective=g,
            features=f,
            score=evaluate(f, g),
        )
        render(out / f"{role}_{seed}", m, x)
        assert not m["flagged"]


if __name__ == "__main__":
    run()
