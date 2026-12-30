"""Locked intention-to-treat analysis. All comparisons use targets as clusters."""

from phase6.density import table, count
from phase6.trial import best
from phase6.core import *
from collections import Counter, defaultdict
from itertools import product
import csv

PAIRS = {
    "primary": ["B2 B1", "A1 A0", "A2 A1", "B1 B0", "B2 A2", "B0 A0", "B1 A1"],
    "strict": ["S3 S2", "S3 S1", "S2 S1"],
    "count": ["B2 B1", "A1 A0", "A2 A1", "B1 B0", "B2 A2"],
}


def avg(v):
    a = [i for i in v if i is not None]
    return float(np.mean(a)) if a else None


def item(x, key, k):
    if not x:
        return dict(N=None, loss=1, hit=0, exact=0, failure=1)
    f = x.get("f", {})
    z = dict(
        path=x["path"],
        seed=x["seed"],
        a=x["theta"][0],
        b=x["theta"][1],
        d=x["theta"][2],
        N=x["N"],
        count_err=abs(x["N"] - k),
        loss=x["loss"],
        hit=int(x["hit"]),
        exact=int(not x["flag"] and x["N"] == k),
        flag=int(x["flag"]),
        failure=int(not x["hit"]),
        steady=x.get("steady"),
        res=x.get("res"),
        sec=x.get("sec"),
        clean=int(eligible(x)),
        error=x.get("error"),
        **count(f),
    )
    if key:
        s = key["f"]
        rel = abs(np.array(x["theta"]) / key["theta"] - 1)
        z.update(
            ssim=x.get("ssim"),
            spatial=int(x.get("ssim", 0) >= 0.8 and not x["flag"]),
            param_err=max(rel),
            recover=int(max(rel) <= 0.10 and not x["flag"]),
        )
        if f.get("count", 0) >= 2:
            z.update(
                area_err=abs(f["area"] - s["area"]),
                nn_err=abs(f["nn"] - s["nn"]),
                tv=0.5 * abs(np.array(f["spectrum"]) - s["spectrum"]).sum(),
            )
    return z


def study():
    assert (R / "done.json").exists()
    keys = load("private/key.json")
    table(
        "truth",
        [
            dict(t=t, seed=x["seed"], path=x["path"], theta=x["theta"], **count(x["f"]))
            for t, x in keys.items()
        ],
    )
    runs = []
    samples = []
    tests = []
    curves = []
    decisions = []
    requests = []
    errors = []
    hr = []
    text = [
        "# 第六阶段原始会话索引",
        "保留模型回答原文，判定采用程序重算。每个标题链接至完整消息、响应、回执与工具定义。",
    ]
    for c in sorted(load("lock.json"), key=lambda x: x["name"]):
        n, m, g, j = c["name"], c["method"], c["suite"], c["j"]
        F = load("runs/" + n + "/final.json")
        z = F["rows"]
        s = len(z)
        key = keys.get(c["t"])
        K = key["f"]["count"] if key else c["k"]
        label = dict(name=n, suite=g, m=m, j=j, t=c["t"], rep=c["rep"], K=K)
        x = z[c["index"] - 1] if c["index"] else None
        first = next((r["i"] for r in z if r["hit"]), None)
        rec = dict(
            **label,
            index=c["index"],
            state=F["state"],
            run_error=F["error"],
            job=F["job"],
            n=s,
            cap=c["cap"],
            first=first,
            wait=first or c["cap"],
            censored=int(not first),
            early=int(s < c["cap"]),
            elapsed=F["elapsed"],
            pool_s=F["candidate_s"],
            sec_sum=sum(r.get("sec", 0) for r in z),
            gate_i=(best(z) or {}).get("i"),
            gate_loss=(best(z) or {}).get("loss", 1),
            clean_share=avg(eligible(y) for y in z),
            flag_share=avg(y["flag"] for y in z),
            **item(x, key, K),
        )
        rec.update({k: F["usage"].get(k, 0) for k in ["calls", "tokens", "cny"]})
        trace = []
        for i in range(1, c["cap"] + 1):
            hist = z[:i]
            b = min([r["penalty"] for r in hist], default=1)
            trace.append(b)
            curves.append(
                dict(
                    **label,
                    i=i,
                    best=b,
                    ever=int(any(r["hit"] for r in hist)),
                    active=int(i <= s),
                )
            )
        rec.update(
            best=trace[-1],
            ever=int(first != None),
            auc=avg(trace),
            after4=trace[3],
            gain=trace[3] - trace[-1],
            missed=int(first != None and not rec["hit"]),
        )
        for r in z:
            l = r["log"]
            samples.append(
                dict(
                    **label,
                    i=r["i"],
                    call=r["call"],
                    source=l["method"],
                    selected=int(c["index"] == r["i"]),
                    focus=int(l.get("focus", False)),
                    box=l.get("box"),
                    pool_index=l.get("pool_index"),
                    EI=l.get("EI"),
                    **item(r, key, K),
                )
            )
        rec["screened"] = sum(r["log"].get("focus", False) for r in z)
        for act in ["direct", "bayes", "local", "pred", "space", "random"]:
            rec[act] = sum(
                r["log"]["method"] == act and r["call"] != "startup" for r in z
            )
        if F["job"]:
            a = load(f"runs/{n}/audit.json")
            job = a["job"]
            text.extend([f"## [{n}](runs/{n}/audit.json)", job["question"]])
            pr = 0
            actions = []
            for e in a["events"]:
                d = e["data"]
                kind = e["kind"]
                if kind == "decision":
                    pr += d["tool"] == "prior"
                    rows = [r for r in z if r["call"] == d["call"]]
                    acts = rows[0]["log"]["method"] if rows else d["tool"]
                    if rows:
                        actions.append(acts)
                    ids = [r["i"] for r in rows]
                    decisions.append(
                        dict(
                            **label,
                            call=d["call"],
                            tool=d["tool"],
                            action=acts,
                            args=dump(d["args"]),
                            reason=d["args"].get("reason"),
                            steps=ids,
                        )
                    )
                    text.append(f"- {acts} {ids} " + str(d["args"].get("reason", "")))
                elif kind == "response":
                    requests.append(
                        dict(
                            **label,
                            model=d["model"],
                            id=d["id"],
                            request=d["request"],
                            **d["usage"],
                        )
                    )
                elif (
                    kind in ["verification_rejected", "api_error"]
                    or kind == "feedback"
                    and isinstance(d["result"], dict)
                    and "error" in d["result"]
                ):
                    errors.append(dict(**label, kind=kind, detail=dump(d)))
            rec.update(
                prior=pr, switch=sum(u != v for u, v in zip(actions, actions[1:]))
            )
            text += [
                "~~~",
                str(job["messages"][-1].get("content")),
                "~~~",
                f"推荐 {c['index']}，程序判定 N={rec['N']}，联合通过 {rec['hit']}。",
            ]
        if x:
            hold = [load(f"hold/{n}/{k}/m.json") for k in range(5)]
            h = [item(r, key, K) for r in hold]
            tests.extend([{**label, **q} for q in h])
            a = stats(hold)
            rec.update(
                risk=a["risk"], hold_mean=a["mean"], hold_sd=a["sd"], hold_N=a["N"]
            )
            for k in [
                "hit",
                "exact",
                "flag",
                "ssim",
                "count_err",
                "area_err",
                "nn_err",
            ]:
                rec["hold_" + k] = avg(v.get(k) for v in h)
            if g in ["twin", "fine"]:
                y = item(load(f"recheck/{n}/m.json"), key, K)
                hr.append(
                    dict(
                        **label,
                        **y,
                        delta=y["loss"] - rec["loss"],
                        origN=rec["N"],
                        origLoss=rec["loss"],
                    )
                )
                rec.update(
                    fine_loss=y["loss"], fine_hit=y["hit"], fine_ssim=y.get("ssim")
                )
        else:
            rec.update(
                hold_mean=1,
                risk=1,
                hold_hit=0,
                hold_exact=0,
                fine_loss=1 if g in ["twin", "fine"] else None,
            )
        runs.append(rec)
    for tag, v in zip(
        "runs online hold curves decisions requests errors recheck".split(),
        [runs, samples, tests, curves, decisions, requests, errors, hr],
    ):
        table(tag, v)
    (R / "DIALOGUE.md").write_text("\n\n".join(text).rstrip() + "\n")
    return runs, curves


METRICS = "loss hit failure exact risk hold_mean hold_sd hold_hit hold_exact hold_flag hold_ssim hold_count_err hold_area_err hold_nn_err ssim spatial recover param_err count_err area_err nn_err tv best ever wait censored auc after4 gain n elapsed sec_sum pool_s cny calls tokens early missed clean_share flag_share prior screened switch direct steady fine_loss fine_hit fine_ssim".split()


def summary(runs, curves):
    agg = []
    by = []
    bc = []
    diff = []
    deltas = []
    test = []
    groups = sorted(set((r["suite"], r["m"]) for r in runs))

    def row(data, ks):
        return {k: avg(x.get(k) for x in data) for k in ks}

    for g, m in groups:
        a = [r for r in runs if r["suite"] == g and r["m"] == m]
        ids = sorted(set(x["j"] for x in a))
        for j in ids:
            local = [r for r in a if r["j"] == j]
            assert len(local) == 3
            by.append(dict(suite=g, m=m, j=j, **row(local, METRICS)))
        for name, ids2 in [("all", ids)] + (
            [(str(h), [j for j in ids if j // 5 == h]) for h in range(3)]
            if g in ["primary", "strict"]
            else []
        ):
            agg.append(
                dict(
                    suite=g,
                    m=m,
                    stratum=name,
                    targets=len(ids2),
                    **row(
                        [
                            x
                            for x in by
                            if x["m"] == m and x["suite"] == g and x["j"] in ids2
                        ],
                        METRICS,
                    ),
                )
            )
        cr = [r for r in curves if r["m"] == m and r["suite"] == g]
        for i in range(1, a[0]["cap"] + 1):
            bc.append(
                dict(
                    suite=g,
                    m=m,
                    i=i,
                    **row([q for q in cr if q["i"] == i], ["best", "ever", "active"]),
                )
            )
    index = {(x["suite"], x["m"], x["j"]): x for x in by}
    for g, pairs in {
        **PAIRS,
        "unknown": ["A2 A2", "B2 B2"],
        "fine": ["A2 A2", "B2 B2"],
    }.items():
        for pair in pairs:
            a, b = pair.split()
            other = dict(unknown="primary", fine="twin").get(g, g)
            ids = sorted(j for u, m, j in index if m == a and g == u)
            draws = np.random.default_rng(6810213).integers(
                0, len(ids), (20000, len(ids))
            )
            for k in METRICS:
                u = [index[g, a, j][k] for j in ids]
                v = [index[other, b, j][k] for j in ids]
                if None in u + v:
                    continue
                y = np.array(u) - v
                name = dict(suite=g, left=a, right=b, reference=other, metric=k)
                for j, yi in zip(ids, y):
                    deltas.append(dict(**name, j=j, value=yi))
                lo, hi = np.percentile(y[draws].mean(axis=1), [2.5, 97.5])
                point = dict(
                    **name,
                    L=np.mean(u),
                    R=np.mean(v),
                    delta=y.mean(),
                    lower=lo,
                    upper=hi,
                    n=len(ids),
                    negative=(y < 0).sum(),
                    positive=(y > 0).sum(),
                )
                if k == "loss" and (g, pair) in [
                    ("primary", "B2 B1"),
                    ("strict", "S3 S2"),
                ]:
                    signs = np.array(list(product([-1, 1], repeat=len(y))))
                    point["p"] = np.mean(np.abs(signs @ y) >= abs(y.sum()) - 1e-12)
                    test.append(point)
                diff.append(point)
    test.sort(key=lambda q: q["p"])
    assert len(test) == 2
    test[0]["holm"] = min(1.0, test[0]["p"] * 2)
    test[1]["holm"] = max(test[0]["holm"], test[1]["p"])
    for k, rows in zip(
        ["summary", "by_target", "budget", "pairs", "deltas", "primary_tests"],
        [agg, by, bc, diff, deltas, test],
    ):
        table(k, rows)
    save(
        "analysis.json",
        dict(agg=agg, by=by, curves=bc, pairs=diff, tests=test, runs=runs),
    )
    print(dump(test))


if __name__ == "__main__":
    summary(*study())
