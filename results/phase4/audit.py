"""Read-only checks of raw numerical data, receipts and projections for Phase 4."""

import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

from patternagent.theory import theory
from phase4.core import R, evaluate, gray, load, measure, qualifies, save, sha
from phase4.live import agent, dump, goal


def csvout(name, rows):
    with (R / f"{name}.csv").open("w", newline="") as f:
        w = csv.DictWriter(
            f, list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n"
        )
        w.writeheader()
        w.writerows(rows)


def check(p):
    r = load(p)
    d = p.parent
    if "error" in r:
        return r
    assert sha(d / "end.npz") == r["digest"]
    with np.load(d / "end.npz") as z:
        f = measure(z["u"])
        assert f == r["f"] and np.array_equal(
            gray(z["u"]), np.asarray(Image.open(d / "u.png"))
        )
        assert np.isfinite(z["v"]).all()
    m = load(d / "meta.json")
    g = goal(R / r["img"] if r["img"] else None, r["k"])
    assert (
        m["objective"] == g
        and m["score"] == evaluate(f, g)
        and qualifies(m) == r["hit"]
    )
    assert r["loss"] == m["score"]["loss"] and r["theta"] == [
        m["config"][k] for k in "abd"
    ]
    L = m["config"].get("L", 40)
    f = f.copy()
    if L != 40 and not f["flat"]:
        f["nn"] *= L / 40
        f["area"] *= (L / 40) ** 2
    return dict(
        path=r["path"],
        a=r["theta"][0],
        b=r["theta"][1],
        d=r["theta"][2],
        **{k: m["config"].get(k, 40) for k in ("n", "T", "dt", "seed", "L")},
        image=r["img"],
        K=r["k"],
        **{
            k: v
            for k, v in r.items()
            if k in ("loss", "hit", "flag", "steady", "res", "sec", "ssim")
        },
        **{
            k: f.get(k)
            for k in (
                "count",
                "area",
                "nn",
                "area_cv",
                "nn_cv",
                "fraction",
                "impurity",
                "circularity",
                "boundary",
            )
        },
        spectrumTV=m["score"]["terms"].get("spectrum", {}).get("error"),
        digest=r["digest"],
    )


def main():
    db = agent().db
    rec = []
    dec = []
    jobs = []
    text = [
        "# 研究交互原文",
        "以下为模型原始表述，含撤销和错误结论。每轮链接含完整请求、参数、工具反馈及用量。以主报告重算表为准。",
    ]
    for p in sorted(R.glob("logs/*-*.json"), key=lambda p: load(p)["job"]["created"]):
        name = p.name.rsplit("-", 1)[0]
        z = load(p)
        j = z["job"]
        ev = z["events"]
        assert db.events(j["id"]) == ev and db.job(j["id"]) == j
        if j["image"]:
            assert np.array_equal(
                np.asarray(Image.open(R / "db" / j["image"])),
                np.asarray(Image.open(R / "blind" / (name[-1] + ".png"))),
            )
            if name.startswith(("det", "rob")):
                s = dump(j["messages"])
                assert not any(
                    x in s for x in ("private/", "blind/", "key.json", "data:image")
                )
        jobs.append(
            dict(
                name=name,
                id=j["id"],
                session=j["sid"],
                state=j["state"],
                elapsed=z["seconds"],
                **z["usage"],
            )
        )
        text.extend([f"## {name} · [审计原件](logs/{p.name})", j["question"]])
        for e in ev:
            v = e["data"]
            if e["kind"] == "decision":
                dec.append(
                    dict(name=name, job=j["id"], tool=v["tool"], args=dump(v["args"]))
                )
                text.append("- " + v["tool"] + " · " + str(v["args"].get("reason", "")))
            if e["kind"] == "response":
                rec.append(
                    dict(
                        name=name,
                        job=j["id"],
                        request=v["request"],
                        id=v["id"],
                        model=v["model"],
                        **v["usage"],
                    )
                )
        text.append(
            "### 模型原答（未作事实背书）\n\n" + str(j["messages"][-1]["content"])
        )
    csvout("jobs", jobs)
    csvout("calls", rec)
    csvout("decisions", dec)
    (R / "DIALOGUE.md").write_text("\n\n".join(text) + "\n")
    assert (
        len(jobs) == len(db.rows("select id from jobs"))
        and len(rec) == db.usage()["calls"]
    )
    for r in db.rows("select data from experiments"):
        x = r["data"]
        assert load(x["path"] + "/m.json") == {
            k: v for k, v in x.items() if k not in ("sid", "job", "id")
        }
    for code in [0, 1]:
        z = np.load(R / f"scan{code}.npz")["classic"]
        for row in z[::500]:
            f = theory(*row[:3])
            assert (
                f["modes"] == row[-1]
                and abs(f["dominant"]["rate"] - row[-2]) < 1e-10
                and abs(f["dominant"]["wavelength"] - row[-3]) < 1e-8
            )
    assert sha(R / "model.json") == load("frozen_test.json")["hash"]
    print(len(rec), len(jobs), db.usage(), flush=True)
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(check, sorted(R.rglob("m.json"))))
    csvout("all", rows)
    totals = dict(
        usage=db.usage(),
        models=dict(Counter(r["model"] for r in rec)),
        jobs=len(jobs),
        events=dict(Counter(r["kind"] for r in db.rows("select kind from events"))),
        fields=len(rows),
        errors=sum("error" in r for r in rows),
        flag=sum(bool(r["flag"]) for r in rows),
    )
    print(totals)
    save("audit.json", totals)


if __name__ == "__main__":
    main()
