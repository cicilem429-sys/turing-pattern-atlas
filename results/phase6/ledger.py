"""Reconcile costs and distinguish the historical best, common gate and submitted answers."""

import csv
from collections import Counter
import sqlite3
from phase6.density import table
from phase6.core import R, load, save, dump, np
from phase6.old import usage


def report():
    z = load("analysis.json")
    rows = z["runs"]
    totals = []
    for g, m in sorted(set((x["suite"], x["m"]) for x in rows)):
        a = [x for x in rows if x["suite"] == g and x["m"] == m]
        v = dict(
            suite=g,
            m=m,
            runs=len(a),
            failed=sum(x["state"] != "completed" for x in a),
            changed=sum(x["index"] != x["gate_i"] for x in a),
            gate=np.mean([x["gate_loss"] for x in a]),
        )
        for k in [
            "n",
            "hit",
            "exact",
            "early",
            "ever",
            "missed",
            "spatial",
            "recover",
            "steady",
            "calls",
            "tokens",
            "cny",
            "prior",
            "screened",
            "switch",
            "direct",
            "pred",
            "space",
            "local",
            "bayes",
            "random",
        ]:
            v[k] = sum(x.get(k) or 0 for x in a)
        actual = [t for x in a for t in load(f"runs/{x['name']}/final.json")["rows"]]
        v["flagged"] = sum(t["flag"] for t in actual)
        v["errors"] = sum("error" in t for t in actual)
        v["unique"] = len(set(tuple(t["theta"]) for t in actual))
        v["maxsteps"] = sum(x["cap"] for x in a)
        v["issued_prior"] = sum(bool(x.get("prior")) for x in a)
        v["nsteady_measured"] = sum(x.get("steady") is not None for x in a)
        totals.append(v)
    table("resources", totals)
    effects = []
    for label, k in [
        ("recommended", "loss"),
        ("common", "gate_loss"),
        ("best", "best"),
    ]:
        diffs = []
        for j in range(15):
            s = [x for x in rows if x["j"] == j and x["suite"] == "primary"]
            diffs.append(
                np.mean([x[k] for x in s if x["m"] == "B2"])
                - np.mean([x[k] for x in s if x["m"] == "B1"])
            )
        d = np.asarray(diffs)
        leave = (d.sum() - d) / 14
        boot = d[np.random.default_rng(6810213).integers(15, size=(20000, 15))].mean(
            axis=1
        )
        effects.append(
            dict(
                rule=label,
                delta=d.mean(),
                lo=np.percentile(boot, 2.5),
                hi=np.percentile(boot, 97.5),
                leave_min=min(leave),
                leave_max=max(leave),
                deltas=diffs,
            )
        )
    table("sensitivity_selection", effects)
    apps = []
    for p in [*sorted(R.glob("runs/*/audit.json")), R / "review.json"]:
        x = load(p)
        name = p.parent.name if p.name == "audit.json" else "review"
        category = (
            "pilot"
            if name.startswith(("pilot", "redo"))
            else "explore"
            if name in ("hypothesis", "review")
            else "formal"
        )
        counts = Counter(e["kind"] for e in x["events"])
        apps.append(
            dict(
                name=name, category=category, job=x["job"]["id"], **x["usage"], **counts
            )
        )
    table("audit_counts", apps)
    api = {}
    for t in ["pilot", "explore", "formal"]:
        api[t] = {
            k: sum(x.get(k, 0) for x in apps if x["category"] == t)
            for k in [
                "calls",
                "tokens",
                "cny",
                "request",
                "response",
                "api_error",
                "verification_rejected",
                "decision",
                "feedback",
            ]
        }
    db = usage("phase6/db")
    assert not db[3] and np.allclose(
        db[:3],
        [sum(t[k] for t in api.values()) for k in ["calls", "tokens", "cny"]],
        rtol=0,
        atol=1e-7,
    )
    assert api["formal"]["calls"] == sum(x["calls"] for x in rows)
    pde = Counter()
    errors = Counter()
    flags = Counter()
    for p in R.rglob("m.json"):
        f = p.relative_to(R).parts
        k = f[0]
        if k == "runs":
            k = (
                "pilot"
                if f[1].startswith(("pilot", "redo"))
                else "explore"
                if f[1] == "hypothesis"
                else "online"
            )
        pde[k] += 1
        a = load(p)
        if "error" in a:
            errors[k] += 1
        if a["flag"]:
            flags[k] += 1
    assert pde["online"] == sum(x["n"] for x in rows)
    assert pde["hold"] + pde["recheck"] + pde["replay"] == load("done.json")["steps"]
    report = dict(
        pde=pde,
        errors=errors,
        flags=flags,
        total=sum(pde.values()),
        db=db,
        api=api,
        duration=load("done.json")["time"] - load("start.json")["time"],
    )
    save("ledger.json", report)
    print(dump(report))


if __name__ == "__main__":
    report()
