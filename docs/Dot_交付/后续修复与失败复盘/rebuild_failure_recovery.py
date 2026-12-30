"""Rebuild the five-run post-hoc audit without new PDE solves/model calls."""

import argparse
import json
import sys
from pathlib import Path


def run(source, dest):
    sys.path.insert(0, str(source))
    from phase6.check import point
    from phase6.core import R, goal, load, sha
    from phase6.trial import best

    assert R == source / "phase6", "Run against the original project, not this copy"
    start = load("start.json")
    assert sha(R / "frozen.json") == start["freeze"]
    assert sha(R / "blind.json") == start["blind"]
    assert all(sha(R / p) == d for p, d in load("frozen.json").items())
    lock = load("lock.json")
    errors = {
        "primary_00_2_B1": "三次均选择有离散告警的第14点；已算点没有合法联合达标值。",
        "primary_01_2_B1": "local(n=5,screened=true) 持续推进时被旧重复调用保护中断。",
        "primary_02_2_B1": "local(n=5) 持续推进时被旧重复调用保护中断。",
        "count_19_1_B0": "local(n=5) 持续推进时被旧重复调用保护中断。",
        "count_18_2_B1": "合法第17点已找到，但三次结构化对象前都附加了说明，旧解析器拒绝。",
    }
    records = []
    for c in lock:
        if c["index"]:
            continue
        name = c["name"]
        base = R / "runs" / name
        assert sha(base / "final.json") == c["digest"]
        f = load(base / "final.json")
        assert f["state"] == "failed" and not f["index"]
        assert all(sha(R / "blind" / (k + ".png")) == d for k, d in load("blind.json").items())
        g = goal(R / c["img"] if c["img"] else None, c["k"])
        for r in f["rows"]:
            assert point(r, c, g, c["seed"])
        w = best(f["rows"])
        assert w is not None and not w["flag"]
        assert w == min((r for r in f["rows"] if not r["flag"]), key=lambda r: (not r["hit"],r["loss"],r["i"]))
        records.append(dict(
            run=name, cause=errors[name], official_pass=False, official_loss=1,
            target_count=g["targets"]["count"], point_count=len(f["rows"]),
            admissible_count=sum(not r["flag"] for r in f["rows"]),
            joint_hits=sum(not r["flag"] and r["hit"] for r in f["rows"]),
            selection_scope="post_hoc_not_official",
            candidate={k: w[k] for k in ("i","N","theta","seed","loss","hit","flag","path","digest")},
            locked_digest=c["digest"],
        ))
    assert set(r["run"] for r in records) == set(errors)
    assert sum(x["point_count"] for x in records) == 105
    assert sum(x["candidate"]["hit"] for x in records) == 4
    with dest.open("x", encoding="utf-8") as f:
        f.write(json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    print("105 existing fields remeasured; 4 post-hoc hits; 5 official failures unchanged.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve())
