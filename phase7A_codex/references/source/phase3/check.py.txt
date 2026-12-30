"""Deep audit, recomputation and threshold sensitivity. No network."""

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from patternagent.evidence import checksum, verify
from patternagent.formulas import check_theory_call
from patternagent.goals import evaluate
from patternagent.media import dump
from patternagent.spot_protocol import measure
from phase3.analyse import load, write
from phase3.live import ROOT, agent

db = agent().db


def inspect(r):
    p = ROOT / r["path"]
    m = json.loads((p / "result.json").read_text())
    if r["id"]:
        assert verify(db, m["sid"], r["id"], r["job"]) == m
    if r["role"] == "search" or not r["id"]:
        with np.load(p / "fields.npz") as z:
            y = z["u"][-1]
            assert measure(y) == m["features"]
            assert evaluate(m["features"], m["objective"]) == m["score"]
            if r["role"] == "search":
                fs = [measure(y, offset=d) for d in (-0.05, 0.05)]
                return dict(
                    name=r["name"],
                    id=r["id"],
                    count=r["count"],
                    minus=fs[0]["count"],
                    plus=fs[1]["count"],
                    boundary=r["boundary"],
                    flagged=r["flagged"],
                    loss=r["loss"],
                    loss_minus=evaluate(fs[0], m["objective"])["loss"],
                    loss_plus=evaluate(fs[1], m["objective"])["loss"],
                )


def run():
    jobs = load("jobs.json")
    rows = load("all.json")
    extra = load("extra.json")
    unknown = []
    claims = []
    blind = []
    for j in jobs:
        job = db.job(j["job"])
        ev = db.events(j["job"])
        calls = {e["data"]["call"]: e["data"] for e in ev if e["kind"] == "decision"}
        valid = set()
        for e in ev:
            x = e["data"]
            if e["kind"] == "sealed":
                valid.add(x["id"])
            if e["kind"] == "response":
                msg = x["message"]
                raw = dump(msg)
                for i in set(
                    re.findall(r"(?<![.a-f0-9])[a-f0-9]{16}(?![a-f0-9])", raw)
                ):
                    claims.append(i)
                    if i not in valid and not any(
                        m["id"] == i
                        and m["name"] == j["name"]
                        and db.job(m["job"])["created"] < job["created"]
                        for m in rows
                    ):
                        unknown.append([j["job"], i])
            if (
                e["kind"] == "feedback"
                and x["call"] in calls
                and "error" not in x["result"]
            ):
                d = calls[x["call"]]
                check_theory_call(x["tool"], d["args"], x["result"])
        if j["name"] in ["k7", "m2", "f8"] and j["mode"] == "start":
            first = job["messages"][0]["content"]
            origin = load("truth/key.json")[j["name"]]
            assert not any(
                t in first
                for t in [
                    "truth/",
                    "blind.png",
                    "771131",
                    "targets/",
                    j["name"] + ".png",
                    "data:image",
                ]
            )
            assert not any(r["id"] in first for r in rows)
            assert checksum(ROOT / "data" / job["image"]) == origin["sha"]
            assert any(
                e["kind"] == "decision" and e["data"]["tool"] == "analyze_target_image"
                for e in ev
            )
            blind.append(
                dict(
                    name=j["name"],
                    hash=origin["sha"],
                    opaque_image=job["image"],
                    sid=j["sid"],
                )
            )
    with ThreadPoolExecutor(max_workers=3) as pool:
        sensitivity = [x for x in pool.map(inspect, rows + extra) if x is not None]
    write("threshold", sensitivity)
    ids = [s["id"] for s in load("summary.json")]
    print("ids", len(claims), unknown, "blind", blind, flush=True)
    print(
        "threshold",
        len(sensitivity),
        sum(x["count"] != x["minus"] or x["count"] != x["plus"] for x in sensitivity),
    )
    for x in sensitivity:
        if x["id"] in ids:
            print(x["name"], x["minus"], x["count"], x["plus"], x["boundary"])
    checks = []
    byid = {r["id"]: r for r in rows}
    for r in rows + extra:
        if r["role"] == "refine" and "exclude" not in r:
            a = byid[r["parent"]]
            assert (
                all(a[k] == r[k] for k in ("a", "b", "d", "seed", "T", "dt"))
                and r["n"] == a["n"] * 2
            )
            checks.append(
                dict(
                    parent=a["id"],
                    original=a["count"],
                    refine=r["count"],
                    still_flagged=r["flagged"],
                    corrected=r["id"] is None,
                )
            )
    assert len(checks) == sum(x["flagged"] for x in rows if x["role"] == "search")
    write("refinements", checks)
    print(
        "refinements",
        len(checks),
        sum(r["still_flagged"] for r in checks),
        sum(r["original"] != r["refine"] for r in checks),
    )
    print("real events", Counter(r["kind"] for r in db.rows("select kind from events")))
    (ROOT / "checks" / "reaudit.json").write_text(
        dump(
            dict(
                blind=blind,
                claims=len(claims),
                unknown=unknown,
                verified=len(rows),
                extra=len(extra),
            )
        )
    )


if __name__ == "__main__":
    run()
