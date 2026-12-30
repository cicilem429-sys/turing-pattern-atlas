"""Audit-only correction of mismatched secondary refinements, retaining original files."""

from concurrent.futures import ProcessPoolExecutor

from patternagent.goals import evaluate, extract
from patternagent.media import dump, render
from patternagent.solver import solve
from phase3.live import ROOT, agent


def repair(req):
    parent, old = req
    p = ROOT / "repairs" / old["id"]
    if (p / "result.json").exists():
        return
    c = parent["config"]
    cfg = {k: c[k] for k in ("a", "b", "d", "T", "seed", "dt", "eps", "steady_tol")}
    cfg["n"] = min(256, 2 * c["n"])
    m, x = solve(**cfg)
    g = parent["objective"]
    f = extract(x["u"][-1], g)
    m.update(
        parent=parent["id"],
        replaces=old["id"],
        objective=g,
        features=f,
        score=evaluate(f, g),
        source="independent repair",
    )
    render(p, m, x)
    print(old["id"], m["flagged"], f["count"], flush=True)


def find():
    db = agent().db
    rows = {r["id"]: r["data"] for r in db.rows("select * from experiments")}
    return [
        (rows[m["parent"]], m)
        for m in rows.values()
        if m["role"] == "refine"
        and m["config"]
        != dict(
            rows[m["parent"]]["config"],
            n=min(256, 2 * rows[m["parent"]]["config"]["n"]),
        )
    ]


if __name__ == "__main__":
    pairs = find()
    (ROOT / "checks" / "mismatch.json").write_text(
        dump(
            [
                dict(
                    parent=a["id"],
                    invalid=b["id"],
                    expected=dict(a["config"], n=192),
                    received=b["config"],
                )
                for a, b in pairs
            ]
        )
    )
    with ProcessPoolExecutor(max_workers=2) as pool:
        list(pool.map(repair, pairs))
