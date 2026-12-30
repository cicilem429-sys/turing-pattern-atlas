"""Analysis of pre-registered sessions. Does not import hidden truth into model contexts."""

import csv
import json

import numpy as np

from patternagent.evidence import review, stats, verify
from patternagent.goals import theta
from patternagent.media import dump
from patternagent.spot_protocol import qualifies
from phase3.live import ROOT, agent, records
from phase3.repair import find

NAMES = list("ABCDE") + ["k7", "m2", "f8"]


def write(name, rows):
    with (ROOT / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(rows)


def load(name):
    return json.loads((ROOT / name).read_text())


def row(name, m, path, idx=None):
    f = m["features"]
    c = m["config"]
    d = m["theory"]["dominant"] or {}
    a, b, ratio = theta(m)
    th = d.get("wavelength")
    z = m["measured_mode"]
    actual = 80 / np.hypot(*z) if z else None
    return dict(
        name=name,
        job=m.get("job"),
        id=m.get("id"),
        role=m["role"],
        source=m["source"],
        parent=m.get("parent"),
        idx=idx,
        a=a,
        b=b,
        d=ratio,
        n=c["n"],
        T=c["T"],
        dt=c["dt"],
        seed=c["seed"],
        metric=m["objective"]["metric"],
        theory=th,
        growth=d.get("rate"),
        dct=actual,
        fft=f.get("wavelength"),
        cells=1600 / th**2 if th else None,
        **{
            k: f.get(k)
            for k in [
                "flat",
                "count",
                "components",
                "boundary",
                "area",
                "nn",
                "circularity",
                "area_cv",
                "nn_cv",
                "impurity",
                "fraction",
            ]
        },
        loss=m["score"]["loss"],
        qualified=qualifies(m),
        steady=m["steady"],
        residual=m["residual"],
        flagged=m["flagged"],
        seconds=m["seconds"],
        path=str(path.relative_to(ROOT)),
    )


def get_focus(db, j, name):
    if name == "m2":
        return load("supplement/selection.json")[0]
    return next(e["data"]["focus"] for e in db.events(j) if e["kind"] == "verified")


def summarize():
    db = agent().db
    summary = []
    allrows = []
    jobs = []
    checks = []
    decisions = []
    calls = []
    images = []
    errors = []
    text = [
        "# 研究过程与原始回答索引",
        "按任务组织。保留当时的回答，包括被后续审计纠正的统计。达标与否以联合门槛复算表为准。工具理由是模型的研究意图，不作为已核验结论。",
    ]
    mismatches = {m["id"] for _, m in find()}
    for name in ["map"] + NAMES:
        rr = records(name)
        sid = rr[0]["sid"]
        for r in rr:
            j = r["job"]
            job = db.job(j)
            events = db.events(j)
            assert job["state"] == r["state"]
            assert load("data/" + j + "/audit.json")["events"] == events
            pdes = [e for e in events if e["kind"] == "attempt"]
            failed = [e for e in events if e["kind"] == "failed_simulation"]
            jobs.append(
                dict(
                    name=name,
                    job=j,
                    sid=sid,
                    state=r["state"],
                    mode=r["mode"],
                    elapsed=r["elapsed"],
                    **r["usage"],
                    attempts=len(pdes),
                    failures=len(failed),
                    decisions=sum(e["kind"] == "decision" for e in events),
                    rejections=sum(
                        e["kind"] == "verification_rejected" for e in events
                    ),
                )
            )
            text.extend(
                [
                    f"## {name} · {j} · {job['state']}",
                    job["question"],
                    f"[原始消息与事件](data/{j}/audit.json) · [原报告](data/{j}/report.md)",
                ]
            )
            for e in events:
                x = e["data"]
                if e["kind"] == "decision":
                    decisions.append(
                        dict(
                            name=name,
                            job=j,
                            tool=x["tool"],
                            reason=x["reason"],
                            args=dump(x["args"]),
                        )
                    )
                    text.append(f"- {x['tool']}　{x['reason']}")
                if e["kind"] == "response":
                    calls.append(
                        dict(
                            name=name,
                            job=j,
                            request=x["request"],
                            response=x["id"],
                            model=x["model"],
                            finish=x["finish"],
                            **{
                                k: v
                                for k, v in x["usage"].items()
                                if isinstance(v, int)
                            },
                        )
                    )
                if e["kind"] in (
                    "error",
                    "failed_simulation",
                    "verification_rejected",
                    "api_error",
                ) or (
                    e["kind"] == "feedback"
                    and isinstance(x["result"], dict)
                    and "error" in x["result"]
                ):
                    errors.append(dict(name=name, job=j, kind=e["kind"], data=x))
            text.append(job["answer"])
        ms = [r["data"] for r in db.experiments(sid)]
        search = [m for m in ms if m["role"] == "search"]
        assert all(
            m["config"]["seed"] == 731
            and all(m["config"][k] == v for k, v in m["objective"]["final"].items())
            for m in search
        )
        if name != "map":
            assert len(search) <= 30
        n = 0
        best = 1.0
        for m in ms:
            p = ROOT / "data" / m["id"]
            rec = row(name, m, p)
            if m["role"] == "search":
                n += 1
                if not m["flagged"]:
                    best = min(best, m["score"]["loss"])
                rec.update(idx=n, best_clean=best)
            if m["id"] in mismatches:
                rec["exclude"] = "mismatched refinement"
                a = load("repairs/" + m["id"] + "/result.json")
                a.update(role="refine")
                checks.append(row(name, a, ROOT / "repairs" / m["id"]))
            allrows.append(rec)
        if name == "map":
            continue
        focus = get_focus(db, rr[0]["job"], name)
        candidate = verify(db, sid, focus, rr[0]["job"])
        g = candidate["objective"]
        verified = [
            m for m in ms if m["role"] in ("grid", "time", "holdout", "validation")
        ]
        if name == "m2":
            for p in sorted((ROOT / "supplement").glob("*/result.json")):
                m = json.loads(p.read_text())
                verified.append(m)
                checks.append(row(name, m, p.parent))
        assert len(verified) == 10 and all(m["parent"] == focus for m in verified)
        hs = [m for m in verified if m["role"] == "holdout"]
        assert sorted(m["config"]["seed"] for m in hs) == list(range(3200000, 3200005))
        val = review(verified, g, candidate)
        s = stats(hs, g)
        quality = sum(qualifies(m) for m in hs)
        grd = next(m for m in verified if m["role"] == "grid")
        half = next(m for m in verified if m["role"] == "time")
        v0 = next(
            m
            for m in verified
            if m["role"] == "validation" and m["config"]["seed"] == 1100001
        )
        f = candidate["features"]
        k = g["targets"]["count"]
        best = min(
            (m for m in search if not m["flagged"]), key=lambda m: m["score"]["loss"]
        )
        base = row(name, candidate, ROOT / "data" / focus)
        extras = [r for r in checks if r["name"] == name]
        summary.append(
            dict(
                **base,
                target=k,
                abs_error=abs(k - f["count"]),
                rel_error=abs(k - f["count"]) / k,
                best_id=best["id"],
                best_loss=best["score"]["loss"],
                best_count=best["features"]["count"],
                max_clean=max(
                    m["features"]["count"] for m in search if not m["flagged"]
                ),
                trials=len(search),
                flagged_search=sum(m["flagged"] for m in search),
                registered=len(ms),
                extra=len(extras),
                state=rr[0]["state"],
                **{
                    z: sum(r["usage"][z] for r in rr)
                    for z in ("calls", "tokens", "cny")
                },
                elapsed=sum(r["elapsed"] for r in rr),
                solver_s=sum(m["seconds"] for m in ms),
                extra_s=sum(r["seconds"] for r in extras),
                grid_delta=val["grid_delta"],
                dt_delta=val["time_delta"],
                sensitivity_ok=val["passed"],
                counts_check=[m["features"]["count"] for m in (v0, grd, half)],
                hold_counts=[m["features"]["count"] for m in hs],
                mean=s["mean"],
                sd=s["std"],
                risk=s["risk"],
                hits=quality,
                hold_steady=s["steady"],
                robust=quality >= 4 and val["passed"],
            )
        )
        if g["image"]:
            truth = load("truth/key.json")[name]
            original = load("truth/" + str(truth["index"]) + "/features.json")
            assert g["targets"] == {k: original[k] for k in g["targets"]}
            images.append(
                dict(
                    name=name,
                    origin=truth,
                    estimated=candidate["config"],
                    delta={
                        k: candidate["config"][k] - truth["config"][k]
                        for k in ("a", "b", "d")
                    },
                    target=original,
                    generated=f,
                    score=candidate["score"],
                )
            )
    write("jobs", jobs)
    write("all", allrows)
    write("extra", checks)
    write("summary", summary)
    write("decisions", decisions)
    write("calls", calls)
    (ROOT / "TRANSCRIPT.md").write_text("\n\n".join(text))
    for key, obj in [
        ("summary", summary),
        ("images", images),
        ("errors", errors),
        ("all", allrows),
        ("extra", checks),
        ("jobs", jobs),
    ]:
        (ROOT / (key + ".json")).write_text(dump(obj))
    print(
        "jobs",
        len(jobs),
        "cost",
        db.usage(),
        "registered",
        len(allrows),
        "extra",
        len(checks),
        "errors",
        len(errors),
    )
    for s in summary:
        print(
            s["name"],
            s["count"],
            round(s["loss"], 4),
            s["qualified"],
            s["hold_counts"],
            s["hits"],
            s["robust"],
            s["counts_check"],
            s["best_id"] == s["id"],
        )


if __name__ == "__main__":
    summarize()
