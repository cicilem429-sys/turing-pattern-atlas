"""Offline remeasurement from field arrays. No provider requests."""

import csv
import hashlib
import json

import numpy as np

from patternagent import Agent
from patternagent.evidence import verify
from patternagent.features import features, read_target, score
from patternagent.goals import evaluate
from patternagent.media import dump


def audit():
    db = Agent().db
    table = []
    checks = {}
    for row in db.rows("SELECT * FROM experiments ORDER BY ts"):
        m = row["data"]
        c = m["config"]
        path = db.root / m["id"] / "fields.npz"
        with np.load(path) as x:
            assert json.loads(str(x["config"])) == c
            assert x["u"].shape == x["v"].shape == (len(x["t"]), c["n"], c["n"])
            assert np.isfinite(x["u"]).all() and np.isfinite(x["v"]).all()
            f = features(x["u"][-1])
        o = m["objective"]
        target = (
            features(read_target(db.root / m["target_image"]), True, o["polarity"])
            if o.get("use_image")
            else None
        )
        if "metric" in o:
            verify(db, row["sid"], m["id"], row["job"], o["id"])
            result = evaluate(f, o)
        else:
            result = score(f, o["kind"], o["goal"], target, o["weights"])
        assert abs(result["loss"] - m["score"]["loss"]) < 1e-10
        assert f["count"] == m["features"]["count"]
        checks[m["id"]] = hashlib.sha256(path.read_bytes()).hexdigest()
        table.append(
            dict(
                job=row["job"],
                experiment=m["id"],
                source=m["source"],
                **c,
                objective=dump(o),
                count=f["count"],
                components=f["components"],
                loss=result["loss"],
                similarity=result["similarity"],
                steady=m["steady"],
                rate=m["rate"],
                seconds=m["seconds"],
            )
        )
    if table:
        with (db.root / "verified_v2.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as fp:
            writer = csv.DictWriter(
                fp, fieldnames=list(dict.fromkeys(k for r in table for k in r))
            )
            writer.writeheader()
            writer.writerows(table)
        (db.root / "field_hashes_v2.json").write_text(dump(checks))
    print("verified", len(table), db.usage())


if __name__ == "__main__":
    audit()
