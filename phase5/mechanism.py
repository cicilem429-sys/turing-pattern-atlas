"""Post-hoc mechanism checks. No retraining, interventions or added solves."""

import csv
import numpy as np
from phase5.results import T, table, mean, select, out
from phase5.core import load, eligible
from phase5.design import normalized, BOUNDS
from patternagent.theory import theory
from patternagent.provider import cost


def main():
    by = []
    stages = []
    events = []
    screen = []
    regimes = []
    poolcost = []
    z = load("tables/analysis.json")["data"]
    for v in z:
        n = v["name"]
        m = v["m"]
        t = v["t"]
        k = v["K"]
        F = load("runs/" + n + "/final.json")
        rows = F["rows"]
        cfg = dict(name=n, t=t, m=m, rep=v["rep"])
        callset = set()
        inds = set()
        points = 0
        if m in [4, 5, 7]:
            a = load("runs/" + n + "/audit.json")
            charged = 0
            for e in a["events"]:
                kind = e["kind"]
                h = e["data"]
                if kind == "request":
                    start = e["ts"]
                if kind == "response":
                    paid = cost(h["model"], h["usage"])
                    charged += paid
                    events.append(
                        dict(
                            **cfg, request=h["request"], delay=e["ts"] - start, cny=paid
                        )
                    )
                if kind == "decision" and h["call"] not in callset:
                    callset.add(h["call"])
                    if h["tool"] == "prior":
                        pts = h["args"].get("points", [])[:3]
                        points += sum(
                            len(p) == 3
                            and all(lo <= x <= hi for x, (lo, hi) in zip(p, BOUNDS))
                            for p in pts
                        )
                if kind == "sealed":
                    inds.add(h["id"])
                if (
                    kind == "feedback"
                    and h["tool"] == "prior"
                    and isinstance(h["result"], dict)
                    and h["result"].get("next_pool_abd_N_g_wave")
                ):
                    assert len(inds) < 24
                    callset.add(len(inds))
            assert abs(charged - v["cny"]) < 1e-6
        foci = {x["i"] - 1 for x in rows if x["log"].get("focus")} | {
            i for i in callset if type(i) == int
        }
        plain = {x["i"] - 1 for x in rows if x["log"].get("focus") == False}
        poolcost.append(
            dict(
                **cfg,
                filtered_pools=len(foci),
                plain_pools=len(plain),
                cheap_screen=512 * len(foci),
                theory_queries=points,
            )
        )
        for i, r in enumerate(rows):
            p = r["theta"]
            a, b, d = p
            th = theory(*p)
            tag = (
                "ode_unstable"
                if not th["ode_stable"]
                else "no_turing"
                if not th["turing"]
                else "slow"
                if th["dominant"]["rate"] < 0.03
                else "eligible"
            )
            if i:
                dist = np.linalg.norm(
                    normalized([x["theta"] for x in rows[:i]]) - normalized(p), axis=1
                )
                near = float(dist.min())
            else:
                near = None
            prev = min([x["penalty"] for x in rows[:i]], default=1)
            by.append(
                dict(
                    **cfg,
                    i=i + 1,
                    regime=tag,
                    N=r["N"],
                    maxdensity=int(r["N"] >= 18 and eligible(r)),
                    flag=int(r["flag"]),
                    clean=int(eligible(r)),
                    hit=int(r["hit"]),
                    loss=r["loss"],
                    action=r["log"]["method"],
                    recommended=int(i + 1 == v["index"]),
                    near=near,
                    gain=max(0, prev - r["penalty"]),
                    improved=int(prev > r["penalty"]),
                )
            )
    table("mechanisms", by)
    table("api_time", events)
    table("pools", poolcost)
    for m in range(1, 8):
        for lo, hi in [(1, 4), (5, 12), (13, 24)]:
            a = [r for r in by if r["m"] == m and lo <= r["i"] <= hi]
            stages.append(
                dict(
                    m=m,
                    stage=f"{lo}-{hi}",
                    n=len(a),
                    **{
                        k: mean(x.get(k) for x in a)
                        for k in ("near", "gain", "improved", "clean", "hit", "flag")
                    },
                )
            )
        for group in ["D", "CDyz", T]:
            a = select(by, m, group)
            for tag in ["ode_unstable", "no_turing", "slow", "eligible"]:
                b = [x for x in a if x["regime"] == tag]
                regimes.append(
                    dict(
                        m=m,
                        group=group,
                        tag=tag,
                        n=len(b),
                        **{
                            k: sum(x[k] for x in b)
                            for k in (
                                "clean",
                                "maxdensity",
                                "hit",
                                "recommended",
                                "flag",
                            )
                        },
                    )
                )
    table("stages", stages)
    table("regimes", regimes)
    # Blind diagnostic on observations generated without priors, preserving all denominators.
    search = list(csv.DictReader(open(out / "search.csv", encoding="utf-8-sig")))
    unfiltered = [x for x in search if x["m"] in ["1", "2"]]
    for group in [T, "Auv", "Bwx", "CDyz", "D"]:
        a = [q for q in unfiltered if q["t"] in group]
        b = [x for x in a if x["growth"] and float(x["growth"]) >= 0.03]
        for label, subset in [
            ("all", a),
            ("turing_g", b),
            ("near", [x for x in b if abs(float(x["pred"]) - float(x["K"])) <= 1]),
            ("far", [x for x in b if abs(float(x["pred"]) - float(x["K"])) > 1]),
        ]:
            screen.append(
                dict(
                    group=group,
                    stage=label,
                    n=len(subset),
                    **{
                        k: sum(int(x[k]) for x in subset)
                        for k in ("clean", "hit", "flag", "exact")
                    },
                    mae=mean(
                        float(x["ae"]) for x in subset if x["ae"] and x["clean"] == "1"
                    ),
                    bias=mean(
                        float(x["bias"])
                        for x in subset
                        if x["bias"] and x["clean"] == "1"
                    ),
                )
            )
    table("screen", screen)


if __name__ == "__main__":
    main()
