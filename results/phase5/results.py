"""Derive tables solely from locked receipts. No requests or PDE calls."""

from collections import Counter
import csv
import numpy as np
from phase5.core import R, load, eligible, dump, save, stats
from phase5.trial import best
from phase5.design import features, predict, MODEL

T = "ABCDuvwxyz"
names = [
    "",
    "随机",
    "网格",
    "贝叶斯",
    "普通智能体",
    "先验智能体",
    "先验贝叶斯",
    "限池智能体",
]
groups = {
    "all": T,
    "ABC": "ABC",
    "hard": "D",
    "number": "ABCD",
    "image": "uvwxyz",
    "low": "Auv",
    "mid": "Bwx",
    "high": "CDyz",
}
keys = "area nn circularity area_cv nn_cv impurity fraction boundary".split()
out = R / "tables"


def table(key, rows):
    out.mkdir(exist_ok=True)
    if not rows:
        return
    with (out / (key + ".csv")).open("w", encoding="utf-8-sig") as f:
        c = csv.DictWriter(
            f, list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n"
        )
        c.writeheader()
        c.writerows(rows)


def mean(x):
    y = [a for a in x if a is not None]
    return float(np.mean(y)) if y else None


def select(data, m=None, t=T):
    return [x for x in data if (not m or x["m"] == m) and x["t"] in t]


def taskavg(data, key):
    return mean(mean(x.get(key) for x in data if x["t"] == t) for t in T)


def info(r, K, key):
    f = r.get("f", {})
    a, b, d = r["theta"]
    z = dict(
        path=r["path"],
        seed=r["seed"],
        a=a,
        b=b,
        d=d,
        K=K,
        N=r["N"],
        deltaN=r["N"] - K,
        absN=abs(r["N"] - K),
        loss=r["loss"],
        hit=int(r["hit"]),
        exact=int(not r["flag"] and r["N"] == K),
        flag=int(r["flag"]),
        valid=int(not r["flag"]),
        clean=int(eligible(r)),
        error=r.get("error"),
        steady=r.get("steady"),
        res=r.get("res"),
        sec=r.get("sec"),
        ssim=r.get("ssim"),
        **{k: f.get(k) for k in keys},
    )
    if key:
        x = key["f"]
        rel = abs(np.array(r["theta"]) / key["theta"] - 1)
        z.update(
            rel_a=rel[0],
            rel_b=rel[1],
            rel_d=rel[2],
            maxrel=max(rel),
            recover=int(max(rel) <= 0.1 and not r["flag"]),
            spatial=int(r.get("ssim", -1) >= 0.8 and not r["flag"]),
        )
        if f and not f["flat"]:
            z.update(
                {
                    k + "_abs": abs(f[k] - x[k]) if f.get(k) != None else None
                    for k in keys
                }
            )
            z["TV"] = 0.5 * np.abs(np.array(f["spectrum"]) - x["spectrum"]).sum()
    return z


def records():
    assert (R / "finished.json").exists()
    key = load("private/key.json")
    pause = load("pause.json")
    tasks = []
    points = []
    hold = []
    controls = []
    decisions = []
    responses = []
    curves = []
    mistakes = []
    transcript = [
        "# 智能体真实研究记录",
        "模型文字按原样保存，含可能的错误。以 [逐次记录](tables/search.csv) 与 [锁定结果](tables/runs.csv) 为准。",
    ]
    table(
        "targets",
        [
            dict(
                t=t,
                path=x["path"],
                seed=x["seed"],
                a=x["theta"][0],
                b=x["theta"][1],
                d=x["theta"][2],
                K=x["f"]["count"],
                **{k: x["f"][k] for k in keys},
            )
            for t, x in key.items()
        ],
    )
    for c in sorted(load("lock.json"), key=lambda x: x["name"]):
        t, n, m = c["t"], c["name"], c["method"]
        j = c["rep"]
        label = dict(name=n, t=t, rep=j, m=m)
        target = key.get(t)
        K = c["k"] or target["f"]["count"]
        f = load(f"runs/{n}/final.json")
        rows = f["rows"]
        s = len(rows)
        x = rows[c["index"] - 1] if c["index"] else None
        y = best(rows)
        mn = min(
            (r for r in rows if not r["flag"]), key=lambda r: r["loss"], default=None
        )
        first = next((r["i"] for r in rows if r["hit"]), None)
        p = pause.get(n)
        rec = dict(
            **label,
            state=f["state"],
            error=f["error"],
            job=f["job"],
            n=s,
            rng=c["rng"],
            elapsed=f["elapsed"] + (p["end"] - p["start"] if p else 0),
            paused=int(p != None),
            solver_s=sum(r.get("sec", 0) for r in rows),
            pool_s=f["candidate_s"],
            index=c["index"],
            best_i=mn["i"] if mn else None,
            gate_i=y["i"] if y else None,
            gate_loss=y["loss"] if y else 1,
            first=first,
            censored=int(not first),
            wait=first or 24,
            early=int(s < 24),
            joint_points=sum(r["hit"] for r in rows),
            valid_share=sum(not r["flag"] for r in rows) / max(s, 1),
            clean_share=sum(eligible(r) for r in rows) / max(s, 1),
        )
        rec.update({k: f["usage"].get(k, 0) for k in ["calls", "tokens", "cny"]})
        if x:
            rec.update(info(x, K, target))
        else:
            rec.update(
                K=K,
                loss=1,
                hit=0,
                exact=0,
                ssim=None,
                spatial=0 if target else None,
                recover=0 if target else None,
            )
        trace = []
        for i in range(1, 25):
            a = rows[:i]
            bestval = min([r["penalty"] for r in a], default=1)
            trace.append(bestval)
            curves.append(
                dict(
                    **label,
                    i=i,
                    active=int(i <= s),
                    best=bestval,
                    ever=int(any(r["hit"] for r in a)),
                    ever_exact=int(any(not r["flag"] and r["N"] == K for r in a)),
                )
            )
        rec.update(
            best=trace[-1],
            ever=int(first != None),
            auc=mean(trace),
            early4=trace[3],
            late_gain=trace[11] - trace[-1],
            late_gain8=trace[7] - trace[-1],
            choice_gap=rec["loss"] - trace[-1],
            missed=int(first != None and not rec["hit"]),
            matched_best=int(rec["index"] == rec["gate_i"] and x != None),
        )
        for r in rows:
            u = info(r, K, target)
            z = features(r["theta"])
            if z:
                pred = predict(z, MODEL)
                u.update(
                    pred=pred,
                    bias=pred - r["N"],
                    ae=abs(pred - r["N"]),
                    growth=z["rate"],
                    modes=z["modes"],
                    wave=40 / z["sqrtX"],
                )
            log = r["log"]
            points.append(
                dict(
                    **label,
                    **u,
                    i=r["i"],
                    call=r["call"],
                    action=log["method"],
                    focused=int(log.get("focus", False)),
                    pool_seed=c["rng"] + 100 * (r["i"] - 1)
                    if "pool_index" in log
                    else None,
                    choice=log.get("pool_index"),
                    EI=log.get("EI"),
                    mu=log.get("mu"),
                    sd=log.get("sd"),
                    box=log.get("box"),
                    submitted=int(r["i"] == c["index"]),
                    loss_running=trace[r["i"] - 1],
                )
            )
        action = Counter(r["log"]["method"] for r in rows)
        for a in ["random", "direct", "local", "bayes", "space", "pred", "grid"]:
            rec[a] = action[a]
        rec["focused"] = sum(r["log"].get("focus", False) for r in rows)
        if f["job"]:
            audit = load("runs/" + n + "/audit.json")
            job = audit["job"]
            transcript.extend([f"## [{n}](runs/{n}/audit.json)", job["question"]])
            seen = set()
            acts = []
            pr = math = err = rejected = 0
            for e in audit["events"]:
                h = e["data"]
                kind = e["kind"]
                if kind == "response":
                    responses.append(
                        dict(
                            **label,
                            id=h["id"],
                            request=h["request"],
                            model=h["model"],
                            finish=h["finish"],
                            **h["usage"],
                        )
                    )
                if kind == "decision":
                    if h["call"] in seen:
                        continue
                    seen.add(h["call"])
                    args = h["args"]
                    tool = h["tool"]
                    pts = [r for r in rows if r["call"] == h["call"]]
                    if tool == "prior":
                        pr += 1
                        math += min(3, len(args.get("points", [])))
                    a = pts[0]["log"]["method"] if pts else tool
                    if pts:
                        acts.append(a)
                    ids = [r["i"] for r in pts]
                    decisions.append(
                        dict(
                            **label,
                            tool=tool,
                            call=h["call"],
                            action=a,
                            reason=args.get("reason"),
                            args=dump(args),
                            ids=ids,
                        )
                    )
                    transcript.append(
                        f"- {tool} / {a} {ids}　" + str(args.get("reason", ""))
                    )
                if kind == "verification_rejected":
                    rejected += 1
                if (
                    kind == "feedback"
                    and isinstance(h["result"], dict)
                    and "error" in h["result"]
                ):
                    err += 1
                if (
                    kind == "verification_rejected"
                    or (
                        kind == "feedback"
                        and isinstance(h["result"], dict)
                        and "error" in h["result"]
                    )
                    or kind in ("retry", "api_error")
                ):
                    mistakes.append(dict(**label, kind=kind, detail=dump(h)))
            rec.update(
                prior=pr,
                math_max=math,
                tool_errors=err,
                rejected=rejected,
                switch=sum(a != b for a, b in zip(acts, acts[1:])),
                batches=len(acts),
            )
            answer = next(
                (
                    v.get("content")
                    for v in reversed(job["messages"])
                    if v["role"] == "assistant" and not v.get("tool_calls")
                ),
                None,
            )
            transcript.extend(
                [
                    "",
                    "模型原文（未作事实背书）",
                    "~~~",
                    str(answer),
                    "~~~",
                    f"提交 {c['index']}，程序判定联合达标 {rec['hit']}，门槛优先最优 {rec['gate_i']}，损失最低 {rec['best_i']}。",
                    "",
                ]
            )
        if x:
            hs = [load(f"hold/{n}/{b}/m.json") for b in range(5)]
            for r in hs:
                hold.append(dict(**label, **info(r, K, target)))
            st = stats(hs)
            rec.update(
                risk=st["risk"],
                hold_mean=st["mean"],
                hold_sd=st["sd"],
                hold_hit=st["hits"] / 5,
                hold_flag=mean(r["flag"] for r in hs),
                hold_exact=mean(not r["flag"] and r["N"] == K for r in hs),
                hold_N=st["N"],
            )
            for k in ("gridcheck", "half", "replay"):
                path = R / k / n / "m.json"
                if path.exists():
                    r = load(path)
                    controls.append(
                        dict(
                            **label,
                            kind=k,
                            **info(r, K, target),
                            origN=x["N"],
                            dN=r["N"] - x["N"],
                            loss_change=r["loss"] - x["loss"],
                            origHit=int(x["hit"]),
                            flip=int(r["hit"] != x["hit"]),
                        )
                    )
        else:
            rec.update(risk=1, hold_mean=1, hold_hit=0, hold_exact=0)
        tasks.append(rec)
    for k, z in zip(
        [
            "runs",
            "search",
            "hold",
            "controls",
            "decisions",
            "calls",
            "curves",
            "errors",
        ],
        [tasks, points, hold, controls, decisions, responses, curves, mistakes],
    ):
        table(k, z)
    (R / "DIALOGUE.md").write_text("\n\n".join(transcript).rstrip() + "\n")
    return tasks, curves, points, hold, controls


metrics = "loss hit risk exact best ever wait auc early4 late_gain late_gain8 choice_gap missed matched_best valid_share clean_share n early elapsed solver_s pool_s cny calls tokens ssim spatial recover maxrel hold_mean hold_sd hold_hit hold_exact hold_flag prior switch direct focused tool_errors rejected area_abs nn_abs absN circularity TV".split()
pairs = [(5, 4), (6, 3), (5, 6), (4, 3)]


def summarize(data, curves):
    summary = []
    paired = []
    details = []
    budget = []
    for label, subset in {**groups, **{t: t for t in T}, "strict": "AC"}.items():
        for m in range(1, 7) if label != "strict" else [6, 7]:
            a = select(data, m, subset)
            if label == "strict":
                a = [x for x in a if x["rep"] <= 3]
            summary.append(
                dict(
                    group=label, m=m, runs=len(a), **{k: taskavg(a, k) for k in metrics}
                )
            )
            b = select(curves, m, subset)
            if label == "strict":
                b = [x for x in b if x["rep"] <= 3]
            for i in range(1, 25):
                d = [x for x in b if x["i"] == i]
                budget.append(
                    dict(
                        group=label,
                        m=m,
                        i=i,
                        **{
                            k: taskavg(d, k)
                            for k in ("active", "best", "ever", "ever_exact")
                        },
                    )
                )
        for l, r in pairs if label != "strict" else [(7, 6)]:
            b = {x["name"]: x for x in data}
            a = select(data, l, subset)
            delta = []
            for x in a:
                y = b[x["name"][:-1] + str(r)]
                diff = {
                    k: x[k] - y[k]
                    for k in metrics
                    if x.get(k) != None and y.get(k) != None
                }
                delta.append(dict(t=x["t"], rep=x["rep"], left=l, right=r, **diff))
            if label in ("strict", "all"):
                details.extend(delta)
            draws = np.random.default_rng(98531).integers(
                len(subset), size=(10000, len(subset))
            )
            for k in metrics:
                p = [mean(x.get(k) for x in delta if x["t"] == t) for t in subset]
                if None in p:
                    continue
                z = np.array(p)
                lo, hi = np.percentile(z[draws].mean(axis=1), [2.5, 97.5])
                paired.append(
                    dict(
                        group=label,
                        left=l,
                        right=r,
                        key=k,
                        delta=z.mean(),
                        lower=lo if label == "all" else None,
                        upper=hi if label == "all" else None,
                        tasks=len(z),
                        lt=sum(z < 0),
                        gt=sum(z > 0),
                        tie=sum(z == 0),
                    )
                )
    for k, z in [
        ("summary", summary),
        ("paired", paired),
        ("paired_runs", details),
        ("budget", budget),
    ]:
        table(k, z)
    return summary, paired, budget


def explore(data, points, hold, controls):
    sel = [p for p in points if p["m"] != 7]
    bins = []
    for label, box in [
        ("a", [0, 0.1, 0.2, 0.3, 0.41]),
        ("b", [0, 0.9, 1.2, 1.5, 1.81]),
        ("d", [0, 20, 35, 50, 66]),
        ("growth", [0, 0.03, 0.1, 0.2, 0.3, 1]),
        ("pred", [-99, 11, 16, 18, 99]),
    ]:
        for lo, hi in zip(box, box[1:]):
            for title, ms in [("random+grid", [1, 2]), ("six", range(1, 7))]:
                rows = [
                    p
                    for p in sel
                    if p["m"] in ms and label in p and lo <= p[label] < hi
                ]
                good = [p for p in rows if p["clean"]]
                bins.append(
                    dict(
                        algorithm=title,
                        var=label,
                        lo=lo,
                        hi=hi,
                        n=len(rows),
                        clean=len(good),
                        predicted_clean=sum("ae" in x for x in good),
                        mae=mean(x.get("ae") for x in good),
                        bias=mean(x.get("bias") for x in good),
                        share=mean(p["clean"] for p in rows),
                    )
                )
    table("prediction", bins)

    def summary(z):
        a = np.array([p for p in z if p != None])
        if not len(a):
            return dict(count=0)
        return dict(
            count=len(a),
            mean=a.mean(),
            sd=a.std(),
            lo=a.min(),
            hi=a.max(),
            p25=np.percentile(a, 25),
            median=np.median(a),
            p75=np.percentile(a, 75),
        )

    table(
        "hold_features",
        [
            dict(m=m, t=t, key=k, **summary([p.get(k) for p in select(hold, m, t)]))
            for m in range(1, 8)
            for t in T
            for k in ["N", "loss", "hit", "exact", "flag", "ssim", "TV"] + keys
        ],
    )
    time = []
    for m in range(1, 8):
        rows = select(data, m)
        p = select(points, m)
        time.append(
            dict(
                m=m,
                n=len(rows),
                online=len(p),
                clean=sum(x["clean"] for x in p),
                flags=sum(x["flag"] for x in p),
                errors=sum(bool(x["error"]) for x in p),
                near=sum(bool(x["steady"]) for x in p),
                duplicates=sum(
                    x["n"]
                    - len(
                        set(
                            (q["a"], q["b"], q["d"])
                            for q in p
                            if q["name"] == x["name"]
                        )
                    )
                    for x in rows
                ),
                **{
                    k: sum(x.get(k, 0) for x in rows)
                    for k in "elapsed solver_s pool_s calls cny tokens early missed prior math_max switch batches rejected tool_errors direct random grid local bayes space pred focused".split()
                },
            )
        )
    table("cost", time)


def main():
    data, curves, points, hold, controls = records()
    summary, paired, budget = summarize(data, curves)
    explore(data, points, hold, controls)
    save(
        "tables/analysis.json",
        dict(data=data, summary=summary, paired=paired, budget=budget),
    )


if __name__ == "__main__":
    main()
