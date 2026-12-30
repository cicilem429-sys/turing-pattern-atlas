"""Check independent arithmetic and replay charges without invoking a provider."""

import csv, json, hashlib, re, shutil, sqlite3
from pathlib import Path
from collections import Counter
import numpy as np

P = Path(__file__).resolve().parents[1]
root = P.parent


def data(p):
    return json.loads((root / p).read_text())


def rows(n):
    return list(csv.DictReader((P / "tables" / f"{n}.csv").open(encoding="utf-8-sig")))


def main():
    for f in (P / "references").glob("*PROTOCOL.md"):
        f.write_text(
            re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（原路径 `\2`）", f.read_text())
        )
    for folder in ["patternagent", "phase3", "phase4", "phase5", "phase6"]:
        d = P / "references/source" / folder
        d.mkdir(parents=True, exist_ok=True)
        for f in (root / folder).glob("*.py"):
            shutil.copy(f, d / (f.name + ".txt"))
    for n in [
        "ACCEPTANCE_REPORT_V1.md",
        "ACCEPTANCE_REPORT_V2.md",
        "PHASE3_RESEARCH_REPORT.md",
        "PHASE4_RESEARCH_REPORT.md",
        "phase5/PHASE5_RESEARCH_REPORT.md",
        "phase6/PHASE6_RESEARCH_REPORT.md",
        "phase4/PROTOCOL.md",
        "MATH_MODEL.md",
        "DEVELOPMENT_LOG.md",
    ]:
        s = (root / n).read_text()
        s = re.sub(r"/Users/[^/]+/", "~/ ", s)
        (P / "references" / (n.replace("/", "_") + ".txt")).write_text(s)
    for f in [
        "phase6/plan.json",
        "phase6/lock.json",
        "phase6/start.json",
        "phase6/done.json",
        "phase6/frozen.json",
        "phase6/blind.json",
        "phase4/frozen_test.json",
        "phase4/scale_fit.json",
    ]:
        shutil.copy(root / f, P / "references")
    audit = {}
    m = data("phase4/frozen_test.json")
    assert (
        m["hash"]
        == hashlib.sha256((root / "phase4/model.json").read_bytes()).hexdigest()
    )
    assert not set(map(tuple, m["points"])) & {
        tuple(float(x[k]) for k in "abd") for x in rows("development")
    }
    raw = data("phase6/private/key.json")
    old = {tuple(json.loads(r["theta"])) for r in rows("test120")} | {
        tuple(float(x[k]) for k in "abd") for x in rows("development")
    }
    assert not old & {tuple(r["theta"]) for r in raw.values()}
    assert len({raw[f"im{i:02d}"]["seed"] for i in range(15)}) == 15
    audit["eligible"] = dict(
        Counter(r["classic"] + "_" + r["form"] for r in rows("test120"))
    )
    audit["budget"] = sum(c["cap"] for c in data("phase6/plan.json"))
    audit["hold_unique"] = len({r["seed"] for r in rows("hold")})
    audit["by_K"] = {
        k: [
            sum(
                int(x[t])
                for x in rows("jobs")
                if x["K"] == str(k) and x["suite"] == "count"
            )
            for t in ["hit", "exact", "fail"]
        ]
        for k in [10, 15, 18, 20]
    }
    stats = Counter()
    for x in rows("trials"):
        r = data("phase6/" + x["path"] + "/m.json")
        if r["N"] < 2:
            assert r["loss"] == 1
            continue
        f = r["f"]
        img = r["img"]
        if img:
            y = raw[Path(img).stem]["f"]
            w = dict(
                count=3,
                area=1,
                nn=1,
                area_cv=1,
                nn_cv=1,
                circularity=1,
                fraction=1,
                spectrum=2,
                impurity=1,
            )
        else:
            y = dict(count=r["k"], circularity=1, area_cv=0, nn_cv=0, impurity=0)
            w = dict(count=50, circularity=15, area_cv=12.5, nn_cv=12.5, impurity=10)

        def err(k):
            if k == "spectrum":
                return sum(abs(a - b) for a, b in zip(f[k], y[k])) / 2
            return abs(f[k] - y[k]) / (y[k] if k in ["count", "area", "nn"] else 1)

        L = sum(v * min(1, err(k)) for k, v in w.items()) / sum(w.values())
        ok = (
            not r["flag"]
            and L <= 0.15
            and f["impurity"] <= 0.1
            and err("count") <= (0.15 if img else 0.1)
        )
        if not img:
            ok = (
                ok
                and f["circularity"] >= 0.82
                and f["nn_cv"] <= 0.22
                and f["area_cv"] <= 0.30
            )
        assert abs(L - r["loss"]) < 1e-11 and ok == r["hit"]
        stats["scored"] += 1
    audit["arithmetic"] = dict(stats)
    for g in rows("groups"):
        ref = next(
            r
            for r in data("phase6/analysis.json")["agg"]
            if r["suite"] == g["suite"]
            and r["m"] == g["method"]
            and r["stratum"] == "all"
        )
        for k in ["loss", "risk", "ssim"]:
            if g[k]:
                assert abs(float(g[k]) - ref[k]) < 1e-12
        assert abs(float(g["hit"]) / float(g["n"]) - ref["hit"]) < 1e-12
    for v in rows("contrasts"):
        if v["rule"] == "penalty" and v["holm"]:
            r = next(
                t
                for t in data("phase6/analysis.json")["tests"]
                if t["suite"] == v["suite"]
            )
            for k in ["p", "holm", "delta"]:
                assert abs(float(v[k]) - r[k]) < 1e-12
    db = sqlite3.connect(
        f"file:{root}/phase6/db/agent.sqlite?mode=ro&immutable=1", uri=True
    )
    sums = Counter()
    for (e,) in db.execute("select data from events where kind='response'"):
        u = json.loads(e)["usage"]
        sums["calls"] += 1
        sums["tokens"] += u["total_tokens"]
        sums["cny"] += (
            u["prompt_cache_hit_tokens"] * 0.04
            + u["prompt_cache_miss_tokens"] * 2
            + u["completion_tokens"] * 8
        ) / 1e6
    audit["api"] = dict(sums)
    assert np.allclose(
        [sums[k] for k in ["calls", "tokens", "cny"]],
        data("phase6/ledger.json")["db"][:3],
    )
    audit["frozen_test_recomputed"] = True
    audit["records"] = len(rows("file_index"))
    (P / "tables/audit.json").write_text(json.dumps(audit, indent=2))
    print(audit)


if __name__ == "__main__":
    main()
