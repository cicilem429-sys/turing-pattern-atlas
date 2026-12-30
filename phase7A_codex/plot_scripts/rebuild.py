"""Build independent compact research tables from per-point records."""

import json, csv, sqlite3, hashlib, sys
from pathlib import Path
import numpy as np

P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P.parent))
from phase4.predict import training, features, fit, predict
from patternagent.tools import TOOLS
from patternagent.spot_protocol import measure


def read(f):
    return json.loads((P.parent / f).read_text())


def table(n, v):
    with (P / "tables" / f"{n}.csv").open("w") as f:
        w = csv.DictWriter(
            f, list(dict.fromkeys(k for r in v for k in r)), lineterminator="\n"
        )
        w.writeheader()
        w.writerows(v)


def main():
    model = read("phase4/model.json")
    train = training()
    refit = fit(model["cols"])
    assert np.allclose(refit["coef"], model["coef"], atol=1e-10, rtol=0)
    print(refit["blocks"], len(read("phase4/dev.json")))
    table("development", [dict(**f, N=v) for f, v in train])
    rows = []
    for r in read("phase4/test.json"):
        x = read("phase4/" + r["path"] + "/m.json")
        with np.load(P.parent / "phase4" / x["path"] / "end.npz") as z:
            assert measure(z["u"]) == x["f"]
        f = features(x["theta"])
        ok = not x["flag"] and x["N"] >= 2 and x["f"]["impurity"] <= 0.1
        rows.append(
            dict(
                path=x["path"],
                seed=x["seed"],
                theta=x["theta"],
                N=x["N"],
                flag=x["flag"],
                form=ok,
                classic=bool(f),
                include=bool(f and ok),
                old=1.5542 * f["X"] if f else None,
                new=predict(f, model) if f else None,
                **f,
            )
        )
    table("test120", rows)
    table(
        "area3",
        list(
            csv.DictReader(
                (P.parent / "phase3/map_clean.csv").open(encoding="utf-8-sig")
            )
        ),
    )
    (P / "references/tools.json").write_text(
        json.dumps({k: v[1] for k, v in TOOLS.items()}, ensure_ascii=False, indent=2)
    )
    out = []
    trials = []
    hold = []
    checks = []
    keys = read("phase6/private/key.json")
    raw_seeds = set()
    for c in read("phase6/lock.json"):
        n = c["name"]
        label = dict(
            name=n, suite=c["suite"], method=c["method"], j=c["j"], rep=c["rep"]
        )
        z = read("phase6/runs/" + n + "/final.json")
        raw_seeds.add(c["seed"])
        data = [read("phase6/" + r["path"] + "/receipt.json") for r in z["rows"]]
        assert data == z["rows"]
        valid = [r for r in data if not r["flag"]]
        gate = min(valid, key=lambda r: (not r["hit"], r["loss"])) if valid else None
        for r in data:
            trials.append(
                dict(
                    **label,
                    i=r["i"],
                    theta=r["theta"],
                    seed=r["seed"],
                    N=r["N"],
                    loss=r["loss"],
                    flag=int(r["flag"]),
                    hit=int(r["hit"]),
                    action=r["log"]["method"],
                    path=r["path"],
                )
            )
        rec = data[c["index"] - 1] if c["index"] else None
        h = [read(f"phase6/hold/{n}/{k}/m.json") for k in range(5)] if rec else []
        for r in h:
            hold.append(
                dict(
                    **label,
                    seed=r["seed"],
                    loss=r["loss"],
                    hit=int(r["hit"]),
                    N=r["N"],
                    flag=int(r["flag"]),
                )
            )
        risk = (
            np.mean([r["loss"] for r in h]) + 0.5 * np.std([r["loss"] for r in h])
            if h
            else 1
        )
        key = keys.get(c["t"])
        K = key["f"]["count"] if key else c["k"]
        y = dict(
            **label,
            K=K,
            n=len(data),
            index=c["index"],
            loss=rec["loss"] if rec else 1,
            gate=gate["loss"] if gate else 1,
            fail=int(not rec),
            hit=int(bool(rec and rec["hit"])),
            N=rec["N"] if rec else None,
            exact=int(bool(rec and rec["N"] == K)),
            risk=risk,
            hold_hit=sum(t["hit"] for t in h) / 5,
            ssim=rec.get("ssim") if rec else None,
            theta=c["theta"],
            param=max(abs(np.array(c["theta"]) / key["theta"] - 1))
            if key and rec
            else None,
            steady=int(bool(rec and rec["steady"])),
            wait=next((r["i"] for r in data if r["hit"]), c["cap"]),
            elapsed=z["elapsed"],
            calls=z["usage"].get("calls", 0),
            cost=z["usage"].get("cny", 0),
            error=z["error"],
        )
        if c["suite"] in ["fine", "twin"]:
            v = read("phase6/recheck/" + n + "/m.json")
            checks.append(
                dict(
                    **label,
                    N=y["N"],
                    loss=y["loss"],
                    newN=v["N"],
                    newLoss=v["loss"],
                    hit=v["hit"],
                )
            )
        out.append(y)
    assert not raw_seeds.intersection(t["seed"] for t in hold)
    table("trials", trials)
    table("hold", hold)
    table("fine", checks)
    table("jobs", out)
    api = []
    for prefix in ["results", "phase3/data", "phase4/db", "phase5/db", "phase6/db"]:
        db = sqlite3.connect(
            "file:" + str(P.parent / prefix / "agent.sqlite") + "?mode=ro&immutable=1",
            uri=True,
        )
        for job, title, q, state in db.execute(
            "select j.id,s.title,j.question,j.state from jobs j join sessions s on j.sid=s.id"
        ):
            calls, tokens, cny = db.execute(
                "select count(*),sum(tokens),sum(cny) from usage where job=?", (job,)
            ).fetchone()
            events = [
                (k, json.loads(t))
                for k, t in db.execute(
                    "select kind,data from events where job=?", (job,)
                )
            ]
            api.append(
                dict(
                    source=prefix,
                    job=job,
                    state=state,
                    calls=calls,
                    tokens=tokens or 0,
                    cny=cny or 0,
                    responses=sum(k == "response" for k, d in events),
                    reject=sum(k == "verification_rejected" for k, d in events),
                    tools=" ".join(
                        str(d.get("tool", "")) for k, d in events if k == "decision"
                    ),
                )
            )
    table("api", api)
    print(
        len(out),
        len(trials),
        len(hold),
        sum(x["calls"] for x in api),
        sum(x["cny"] for x in api),
    )


if __name__ == "__main__":
    main()
