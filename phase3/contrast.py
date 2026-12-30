"""Post hoc paired check of two counterexamples already found by PatternAgent."""

from concurrent.futures import ProcessPoolExecutor

from patternagent.goals import evaluate, extract, theta
from patternagent.media import dump, render
from patternagent.solver import solve
from phase3.live import ROOT, agent
from phase3.longrun import wavelength

IDS = ["1d62c907bf5b4cc8", "0a363831d3ec49fb", "67a44f01de534ba1", "cb1ebb72b0664abf"]


def run(eid):
    m = agent().db.rows("select data from experiments where id=?", eid)[0]["data"]
    g = m["objective"]
    out = []
    for s in range(5100000, 5100005):
        r, x = solve(*theta(m), seed=s, **g["final"])
        f = extract(x["u"][-1], g)
        r.update(
            features=f,
            objective=g,
            score=evaluate(f, g),
            parent=eid,
            source="post hoc contrast",
        )
        render(ROOT / "contrast" / eid / str(s), r, x)
        out.append(
            dict(
                parent=eid,
                seed=s,
                count=f["count"],
                area=f["area"],
                nn=f["nn"],
                impurity=f["impurity"],
                theory=r["theory"]["dominant"]["wavelength"],
                actual=wavelength(x["u"][-1]),
                flagged=r["flagged"],
            )
        )
    return out


if __name__ == "__main__":
    p = ROOT / "contrast"
    p.mkdir(exist_ok=False)
    (p / "design.json").write_text(
        dump(dict(ids=IDS, seeds=list(range(5100000, 5100005))))
    )
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, IDS))
    (p / "summary.json").write_text(dump(results))
    print([[r["count"] for r in sample] for sample in results])
