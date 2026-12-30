"""Read-only audit of formal studies, apart from generated checksums and QC report."""

from phase6.core import R, load, sha, goal, save, measure, gray, qualifies, evaluate
from phase6.design import ranked, pool, propose, BOUNDS, features, predict, MODEL
from phase6.trial import best, schedule, Q, SYS
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import numpy as np
from PIL import Image
import json


def point(r, c, g, seed, side=96, dt=0.05):
    assert r["seed"] == seed and r["img"] == c["img"] and r["k"] == c["k"]
    d = R / r["path"]
    assert all(l <= v <= h for v, (l, h) in zip(r["theta"], BOUNDS))
    assert all(r[k] == v for k, v in load(d / "m.json").items())
    if "error" in r:
        assert r["loss"] == 1 and r["flag"] and not r["hit"]
        return 0
    assert sha(d / "end.npz") == r["digest"]
    m = load(d / "meta.json")
    cfg = m["config"]
    assert [cfg[k] for k in "abd"] == r["theta"]
    assert (cfg["seed"], cfg["n"], cfg["dt"], cfg["eps"], cfg["T"]) == (
        seed,
        side,
        dt,
        0.01,
        300,
    )
    assert m["objective"] == g
    with np.load(d / "end.npz") as z:
        u = z["u"]
        assert np.isfinite(u).all() and np.isfinite(z["v"]).all()
        f = measure(u)
        assert f == r["f"] == m["features"] and np.array_equal(
            gray(u), np.array(Image.open(d / "u.png"))
        )
    assert r["N"] == f["count"] and r["flag"] == m["flagged"]
    assert (
        evaluate(f, g) == m["score"]
        and r["loss"] == m["score"]["loss"]
        and qualifies(m) == r["hit"]
    )
    return 1


def inspect(c):
    n = c["name"]
    d = R / "runs" / n
    m = c["method"]
    strict = m.startswith("S")
    level = 2 if strict else int(m[1])
    F = load(d / "final.json")
    rows = F["rows"]
    assert sha(d / "final.json") == c["digest"] and F["index"] == c["index"]
    assert F["config"] == {k: c[k] for k in F["config"]}
    assert len(rows) <= c["cap"] and len(list(d.glob("*/start.json"))) == len(rows)
    C = Counter()
    if F["job"]:
        a = load(d / "audit.json")
        job = a["job"]
        events = a["events"]
        assert job["id"] == F["job"] and job["opts"]["model"] == "deepseek-flash"
        expected = (
            {"act"}
            if strict
            else {"history", "search"}
            if not level
            else {"history", "search", "prior"}
        )
        assert set(a["schema"]) == expected
        if not strict:
            assert job["messages"][0]["content"] == SYS
        if level <= 1:
            assert (
                "coef" not in str(a["schema"])
                and "1.967359" not in str(a["schema"])
                and "pred" not in str(a["schema"])
            )
        last = 0
        choices = {}
        for e in events:
            data = e["data"]
            if e["kind"] == "request":
                assert set(data["tools"]) == expected
            if e["kind"] == "response":
                assert data["model"] == "deepseek-flash"
                C["responses"] += 1
            if e["kind"] == "decision":
                choices[data["call"]] = data
            if e["kind"] == "feedback":
                if data["tool"] == "prior":
                    assert level > 0
                    if level == 1:
                        assert '"predict"' not in json.dumps(data["result"])
                        assert all(
                            len(x) == 5 for x in data["result"].get("preview", [])
                        )
                if strict and data["result"].get("actual"):
                    i = data["result"]["actual"]["i"]
                    assert i == 5 + last
                    last += 1
                    C["real_actions"] += 1
        if strict:
            assert last == len(rows) - 4
        elif c["index"]:
            assert json.loads(job["answer"])["i"] == c["index"]
        C["sessions"] += 1
    g = goal(R / c["img"] if c["img"] else None, c["k"])
    K = g["targets"]["count"]
    for i, r in enumerate(rows):
        p = d / f"{i + 1:02d}"
        start = load(p / "start.json")
        assert (
            load(p / "receipt.json") == r
            and r["i"] == i + 1
            and all(r[k] == start[k] for k in ("theta", "call", "log"))
        )
        C["attempts"] += 1
        C["fields"] += point(r, c, g, c["seed"])
        log = r["log"]
        act = log["method"]
        assert r["penalty"] == (1 if r["flag"] else r["loss"])
        if m.startswith("B") or m == "S3" and i >= 4:
            q = choices[r["call"]]
            if strict:
                assert (
                    q["tool"] == "act"
                    and q["args"]["step"] == i + 1
                    and q["args"]["method"] == act
                )
            elif act == "direct":
                assert r["theta"] in q["args"]["points"]
            else:
                assert q["args"].get("method", "random") == act
        if strict and (i < 4 or m != "S3"):
            assert act == schedule(m, rows[:i])
        if m.startswith("A"):
            assert act == "bayes"
        if act != "direct":
            raw = pool(c["rng"], i)
            focus = log["focus"]
            if strict or m.startswith("A"):
                assert focus == bool(level) and not log["box"]
            if focus:
                assert level
                idx, pred, _, _ = ranked(raw, K, level)
                P = raw[idx]
                j = log["pool_index"]
                f = features(P[j])
                assert f["rate"] >= 0.03
                assert level == 1 or abs(predict(f, MODEL) - pred[j]) < 1e-8
                C["focused"] += 1
            else:
                P = raw[:64]
            assert len(P) == 64
            t, l = propose(P, rows[:i], act, c["rng"] + i, focus, log["box"])
            assert t == r["theta"]
            if "EI" in l:
                assert abs(log["EI"] - l["EI"]) < 1e-9
    if m.startswith("A") or strict and len(rows) == c["cap"]:
        assert c["index"] == (best(rows) or {}).get("i")
    if not c["index"]:
        C["failed"] += 1
        return C
    rec = rows[c["index"] - 1]
    assert rec["theta"] == c["theta"] and not rec["flag"]
    for k in range(5):
        x = load(f"hold/{n}/{k}/m.json")
        assert x["theta"] == rec["theta"]
        C["hold_fields"] += point(x, c, g, 6700000 + 100 * c["j"] + 10 * c["rep"] + k)
    if c["suite"] in ["fine", "twin"]:
        y = load(f"recheck/{n}/m.json")
        assert y["theta"] == rec["theta"]
        C["fine_fields"] += point(y, c, g, c["seed"], 144, 0.025)
    if (
        c["rep"] == 1
        and c["j"] in [0, 5, 10, 21]
        and c["suite"] in ["primary", "count"]
    ):
        y = load(f"replay/{n}/m.json")
        assert y["f"] == rec["f"] and y["loss"] == rec["loss"]
        assert (R / "replay" / n / "evolution.gif").exists()
        C["replay_fields"] += point(y, c, g, c["seed"])
    return C


def main():
    from phase6.study import plan, follow

    assert load("done.json")["steps"] == len(follow(load("lock.json")))
    assert plan() == load("plan.json")
    assert sha(R / "frozen.json") == load("start.json")["freeze"]
    assert sha(R / "blind.json") == load("start.json")["blind"]
    for path, h in load("frozen.json").items():
        assert sha(R / path) == h
    for k, h in load("blind.json").items():
        f = R / "blind" / f"{k}.png"
        assert sha(f) == h and not Image.open(f).info
    ids = []
    initial = {}
    prompts = {}
    for c in load("lock.json"):
        path = R / "runs" / c["name"]
        key = (c["j"], c["rep"])
        if (path / "audit.json").exists():
            job = load(path / "audit.json")["job"]
            ids.append(job["sid"])
            if c["suite"] == "primary":
                assert prompts.setdefault(key, job["question"]) == job["question"]
        if c["suite"] == "strict":
            points = [
                (r["theta"], r["loss"], r["N"])
                for r in load(path / "final.json")["rows"][:4]
            ]
            assert initial.setdefault(key, points) == points
    assert len(ids) == len(set(ids))
    with ProcessPoolExecutor(7) as ex:
        results = sum(ex.map(inspect, load("lock.json")), Counter())
    print(results)
    save("qc.json", results)


if __name__ == "__main__":
    main()
