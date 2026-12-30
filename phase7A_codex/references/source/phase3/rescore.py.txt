"""Offline common scoring of all V2 acceptance fields without editing any original."""

import csv

import numpy as np

from patternagent import Agent
from patternagent.goals import evaluate
from patternagent.spot_protocol import measure, protocol
from phase3.live import ROOT


def run():
    db = Agent().db
    rows = []
    g = protocol("map")
    for r in csv.DictReader(open("acceptance_v2/experiments.csv")):
        i = r["id"]
        old = db.rows("select data from experiments where id=?", i)[0]["data"]
        with np.load(db.root / i / "fields.npz") as z:
            f = measure(z["u"][-1])
        a = old["features"]
        rows.append(
            dict(
                id=i,
                prior_loss=old["score"]["loss"],
                v3_shape=evaluate(f, g)["loss"],
                prior_count=a["count"],
                count=f["count"],
                boundary=f.get("boundary", 0),
                components=a["components"],
                old_circ=a.get("circularity"),
                new_circ=f.get("circularity"),
                prior_fraction=a.get("fraction"),
                prior_area=a.get("area"),
                new_area=f.get("area"),
            )
        )
    with (ROOT / "rescore.csv").open("w") as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(
        len(rows),
        sum(r["prior_count"] != r["count"] for r in rows),
        sum(r["components"] != r["prior_count"] for r in rows),
        sum((r["old_circ"] or 0) > 0.9 for r in rows),
    )


if __name__ == "__main__":
    run()
