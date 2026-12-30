"""Read-only audit of formal studies, apart from generated checksums and QC report."""

from phase5.core import R, load, sha, goal, save, measure, gray, qualifies, evaluate
from phase5.design import ranked, pool, propose, BOUNDS, features, predict, MODEL
from phase5.trial import best, task, Q, SYS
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


def check(c):
    n = c["name"]
    F = R / "runs" / n
    z = load(F / "final.json")
    M = c["method"]
    assert z["config"] == task(M, c["t"], c["rep"]) == {k: c[k] for k in z["config"]}
    assert sha(F / "final.json") == c["hash"] and z["index"] == c["index"]
    g = goal(R / c["img"] if c["img"] else None, c["k"])
    K = g["targets"]["count"]
    rows = z["rows"]
    cnt = Counter()
    assert len(rows) <= 24 and len(list(F.glob("*/start.json"))) == len(rows)
    for i, r in enumerate(rows):
        p = F / f"{i + 1:02d}"
        start = load(p / "start.json")
        assert (
            load(p / "receipt.json") == r
            and r["i"] == i + 1
            and r["call"] == start["call"]
            and r["theta"] == start["theta"]
        )
        assert r["penalty"] == (1 if r["flag"] else r["loss"])
        cnt["online_fields"] += point(r, c, g, c["seed"])
        cnt["online"] += 1
        if M == 1:
            assert (
                r["theta"]
                == np.random.default_rng(c["rng"] + i)
                .uniform(*np.array(BOUNDS).T)
                .tolist()
            )
        elif M == 2:
            assert r["theta"] == load("grid.json")[n][i]
        elif M == 3 or M == 6 or r["log"]["method"] != "direct":
            log = r["log"]
            focus = log["focus"]
            if M in (3, 4):
                assert not focus
            if M in (6, 7):
                assert focus
            P = pool(c["rng"], i)
            if focus:
                idx, pred, _, _ = ranked(P, K)
                P = P[idx]
                j = log["pool_index"]
                ff = features(P[j])
                assert ff["rate"] >= 0.03 and abs(predict(ff, MODEL) - pred[j]) < 1e-8
                cnt["focus_checked"] += 1
            t, log2 = propose(
                P, rows[:i], log["method"], c["rng"] + i, focus, log["box"]
            )
            assert r["theta"] == t
            if "EI" in log:
                cnt["EI_checked"] += 1
                assert abs(log2["EI"] - log["EI"]) < 1e-9
        else:
            assert M in (4, 5)
    if M in (1, 2, 3, 6):
        assert len(rows) == 24 and (best(rows) or {}).get("i") == c["index"]
    else:
        a = load(F / "audit.json")
        j = a["job"]
        ms = j["messages"]
        assert ms[0]["content"] == SYS and ms[1]["content"].startswith(Q)
        assert set(a["schema"]) == (
            {"history", "search"} if M == 4 else {"history", "search", "prior"}
        )
        assert all(
            e["data"]["model"] == "deepseek-flash"
            for e in a["events"]
            if e["kind"] == "response"
        )
        dec = {
            e["data"]["call"]: e["data"] for e in a["events"] if e["kind"] == "decision"
        }
        for r in rows:
            q = dec[r["call"]]
            assert q["tool"] == "search"
            if r["log"]["method"] == "direct":
                assert r["theta"] in q["args"]["points"]
        if M == 4:
            for e in a["events"]:
                if e["kind"] == "request":
                    assert set(e["data"]["tools"]) == {"history", "search"}
                if e["kind"] == "feedback":
                    txt = json.dumps(e["data"]["result"])
                    assert not any(
                        f'"{s}"' in txt
                        for s in [
                            "prior",
                            "wavelength",
                            "turing",
                            "predict",
                            "theory",
                            "next_pool_abd_N_g_wave",
                        ]
                    )
        if c["index"]:
            assert json.loads(j["answer"])["i"] == c["index"]
        cnt["sessions"] += 1
    if c["index"]:
        rec = rows[c["index"] - 1]
        assert rec["theta"] == c["theta"] and not rec["flag"]
        p = R / "replay" / n
        assert (p / "evolution.gif").exists() and len(
            np.load(p / "fields.npz")["u"]
        ) == 41
        y = load(p / "m.json")
        assert (
            y["f"] == rec["f"] and y["loss"] == rec["loss"] and y["theta"] == c["theta"]
        )
        cnt["replay_fields"] += point(y, c, g, c["seed"])
        for j in range(5):
            y = load(f"hold/{n}/{j}/m.json")
            assert y["theta"] == c["theta"]
            cnt["hold_fields"] += point(
                y, c, g, 940000 + 100 * "ABCDuvwxyz".index(c["t"]) + 10 * c["rep"] + j
            )
        if c["t"] in "ADyz" and c["rep"] == 1:
            for k, side, dt in [("half", 96, 0.025), ("gridcheck", 144, 0.05)]:
                y = load(f"{k}/{n}/m.json")
                assert y["theta"] == c["theta"]
                cnt[k] += point(y, c, g, c["seed"], side, dt)
    return cnt


def main():
    assert (R / "finished.json").exists()
    for p, h in load("freeze.json").items():
        assert sha(R / p) == h
    for s in (R / "reading.txt").read_text().splitlines():
        f, _, h = s.split(maxsplit=2)
        if len(h) == 64:
            assert sha(R.parent / f) == h
    for t, y in load("private/key.json").items():
        p = R / f"blind/{t}.png"
        assert sha(p) == y["sha"] and not Image.open(p).info
    jobs = [load(p)["job"] for p in R.glob("runs/*/audit.json")]
    assert len(set(x["sid"] for x in jobs)) == len(jobs) == 74
    for c in load("plan.json"):
        assert c["t"] != "Z"
        if c["method"] == 4:
            a, b = [load(f"runs/{c['name'][:-1]}{m}/audit.json")["job"] for m in [4, 5]]
            assert a["opts"] == b["opts"] and a["question"] == b["question"]
    with ProcessPoolExecutor(6) as ex:
        total = sum(ex.map(check, load("lock.json")), Counter())
    print(total)
    save("qc.json", total)


if __name__ == "__main__":
    main()
