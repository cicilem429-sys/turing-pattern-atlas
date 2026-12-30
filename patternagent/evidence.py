"""Verification boundary between tool output, solver artifacts and public results."""

import hashlib
import json
from collections import Counter

import numpy as np

from .goals import digest, evaluate, extract, theta
from .solver import flagged, residual
from .theory import stability


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def seal(db, m):
    return dict(
        id=m["id"],
        meta=digest(m),
        files={
            name: checksum(db.root / m["id"] / name)
            for name in ("fields.npz", "result.json", "pattern.png", "evolution.gif")
        },
    )


def verify(db, sid, eid, job=None, goal=None, claims=None, deep=True):
    rows = db.rows("select * from experiments where id=? and sid=?", eid, sid)
    check(rows, "实验编号不存在或跨会话")
    r = rows[0]
    m = r["data"]
    j = r["job"]
    check(not job or j == job, "实验不属于本任务")
    check(
        (m.get("job"), m.get("sid"), m.get("id")) == (j, sid, eid),
        "实验归属不符或旧记录未核验",
    )
    parent = db.rows("select opts from jobs where id=? and sid=?", j, sid)
    check(parent, "任务不存在")
    g = parent[0]["opts"]["contract"]["goal"]
    check(
        g["id"] == digest({k: v for k, v in g.items() if k != "id"})[:16]
        and m["objective"] == g,
        "评价目标或权重已改变",
    )
    check(goal is None or goal == g["id"], "禁止跨目标比较，请在新版本重新求解")
    c = m["config"]
    ref = {
        **c,
        "id": eid,
        "job": j,
        "objective": g,
        "weights": g["weights"],
        "features": m["features"],
        "loss": m["score"]["loss"],
        "steady": m["steady"],
    }
    for key, value in (claims or {}).items():
        check(key in ref, "引用包含未允许字段")
        check(
            digest(value) == digest(ref[key])
            or (
                type(value) in (int, float)
                and type(ref[key]) in (int, float)
                and value == ref[key]
            ),
            f"引用与登记字段 {key} 不符",
        )
    ev = db.rows(
        "select kind,data from events where job=? and kind in ('sealed','attempt')", j
    )
    stamps = [x["data"] for x in ev if x["kind"] == "sealed" and x["data"]["id"] == eid]
    check(len(stamps) == 1 and stamps[0]["meta"] == digest(m), "记录摘要不匹配")
    a = [
        x["data"]
        for x in ev
        if x["kind"] == "attempt"
        and x["data"]["call"] == r["call_id"]
        and x["data"]["idx"] == r["idx"]
    ]
    check(a and a[-1]["source"] == m["source"], "缺少对应求解请求")
    args = a[-1]["config"]
    check(
        all(
            c[k] == args[k]
            for k in ("a", "b", "d", "seed", "n", "dt", "eps", "steady_tol")
        )
        and c["initial_T"] == args["T"]
        and c["T"] == (args.get("extend_to") or args["T"]),
        "与实际调用的参数不符",
    )
    check(seal(db, m) == stamps[0], "文件摘要不一致")
    if not deep:
        return m
    with np.load(db.root / eid / "fields.npz", allow_pickle=False) as z:
        check(
            json.loads(str(z["config"])) == c and abs(z["t"][-1] - c["T"]) < 1e-8,
            "矩阵时间或配置不一致",
        )
        y = np.stack([z["u"][-1], z["v"][-1]])
        check(y.shape == (2, c["n"], c["n"]) and np.isfinite(y).all(), "矩阵无效")
        f = extract(y[0], g)
        check(f == m["features"] and evaluate(f, g) == m["score"], "特征或损失复算不符")
        res = residual(y, *theta(m))
        steady = (
            len(z["rate"]) >= 5
            and max(z["rate"][-5:]) < g["steady_tol"]
            and res < g["steady_tol"]
        )
        check(
            np.isclose(res, m["residual"], atol=1e-12, rtol=1e-9)
            and steady == m["steady"]
            and m["flagged"] == flagged(stability(*theta(m), c["n"], c["dt"])),
            "稳态或离散检查不符",
        )
    return m


def stats(ms, g, failures=0):
    check(ms, "缺少实测数据")
    check(
        len({theta(m) for m in ms}) == 1
        and len({m["config"]["seed"] for m in ms}) == len(ms),
        "参数不一致或种子重复",
    )
    check(
        all(
            m["objective"] == g
            and all(m["config"][k] == v for k, v in g["final"].items())
            for m in ms
        ),
        "正式统计条件不一致",
    )
    values = np.array([m["score"]["loss"] for m in ms])
    limit = g["loss_limit"]
    if g.get("study"):
        from .spot_protocol import qualifies

        successes = sum(qualifies(m) for m in ms)
    elif limit is not None:
        successes = np.sum(values <= limit)
    else:
        successes = 0
    return dict(
        n=len(ms),
        failures=failures,
        mean=float(values.mean()),
        std=float(values.std()),
        risk=float(values.mean() + g["beta"] * values.std()),
        counts=dict(Counter(m["features"]["count"] for m in ms)),
        steady=sum(bool(m["steady"]) for m in ms),
        flagged=sum(bool(m["flagged"]) for m in ms),
        flat=sum(m["features"]["flat"] for m in ms),
        success=None if limit is None else float(successes / (len(ms) + failures)),
    )


def review(ms, g, candidate):
    group = [m for m in ms if theta(m) == theta(candidate)]

    def pick(role, seeds, **override):
        settings = {**g["final"], **override}
        return [
            next(
                (
                    m
                    for m in group
                    if m["role"] == role
                    and m["config"]["seed"] == s
                    and all(m["config"][k] == v for k, v in settings.items())
                ),
                None,
            )
            for s in seeds
        ]

    seeds = g["seeds"]["validation"]
    vs = pick("validation", seeds)
    fine = pick("grid", seeds[:1], n=min(256, g["final"]["n"] * 3 // 2))[0]
    step = pick("time", seeds[:1], dt=g["final"]["dt"] / 2)[0]
    hs = [m for m in group if m["role"] == "holdout"]
    out = dict(holdout=stats(hs, g) if hs else None, paired=None, passed=False)
    if all(vs) and not any(m["flagged"] for m in vs):
        out["paired"] = stats(vs, g)
    if not all(vs + [fine, step]):
        return out
    delta = [abs(vs[0]["score"]["loss"] - m["score"]["loss"]) for m in (fine, step)]
    out.update(
        grid_delta=delta[0],
        time_delta=delta[1],
        passed=bool(
            max(delta) <= g["sensitivity"]
            and not any(
                m["flagged"] or m["features"]["flat"] for m in vs + [fine, step]
            )
        ),
    )
    return out


def memory(db, sid, g, limit=8, exclude=None):
    jobs = db.rows("select id,state,opts from jobs where sid=? order by created", sid)
    ev = db.rows(
        "select job,kind,data from events where job in (select id from jobs where sid=?) and kind in ('verified','failed_simulation','error') order by id",
        sid,
    )
    versions = {}
    pending = []
    accepted = {}
    failures = []
    completed = {j["id"] for j in jobs if j["state"] in ("verified", "done")}
    for e in ev:
        if e["kind"] == "verified" and e["job"] not in completed:
            continue
        if e["kind"] == "verified":
            accepted[e["job"]] = e["data"]
        else:
            failures.append(e)
    rows = []
    invalid = []
    for j in jobs:
        if j["id"] == exclude:
            continue
        c = j["opts"].get("contract")
        if c:
            versions[c["goal"]["id"]] = c["goal"]
        if j["id"] not in accepted and j["state"] != "running":
            pending.append([j["id"], j["state"]])
    for r in db.experiments(sid):
        if r["job"] == exclude:
            continue
        if r["job"] not in accepted:
            invalid.append(r["id"])
            continue
        try:
            m = verify(db, sid, r["id"], deep=False)
        except (ValueError, OSError, KeyError):
            accepted.pop(r["job"], None)
            pending.append([r["job"], "证据损坏"])
            invalid.append(r["id"])
            continue
        if m["objective"]["id"] != g["id"]:
            continue
        rows.append(m)
    from .tools import brief

    rows = [m for m in rows if m["job"] in accepted]
    scores = {}
    for m in rows:
        if m["role"] == "validation":
            scores.setdefault(theta(m), {})[m["config"]["seed"]] = m
    paired = []
    for p, group in scores.items():
        if set(group) == set(g["seeds"]["validation"]) and not any(
            m["flagged"] for m in group.values()
        ):
            paired.append(
                dict(
                    candidate=next(iter(group.values()))["parent"],
                    parameters=p,
                    ids=[m["id"] for m in group.values()],
                    **stats(list(group.values()), g),
                )
            )
    return dict(
        versions=list(versions.values()),
        pending=pending,
        unverified_ids=invalid,
        failures=failures[-limit:],
        history=[dict(job=k, **v) for k, v in accepted.items()][-limit:],
        runs=[
            brief(m)
            for m in [m for m in rows if m["role"] in ("search", "validation")][-limit:]
        ],
        best_paired=min(paired, key=lambda x: x["risk"], default=None),
        total=len(rows),
        flagged=sum(m["flagged"] for m in rows),
        not_steady=sum(not m["steady"] for m in rows),
    )
