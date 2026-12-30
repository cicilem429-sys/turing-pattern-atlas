"""Read-only revalidation of the two acceptance sessions. No API calls."""

import csv
import json
import shutil
from collections import Counter
from pathlib import Path

from acceptance_v2.live import questions
from patternagent import Agent
from patternagent.evidence import checksum, verify
from patternagent.formulas import check_theory_call
from patternagent.media import dump


def run():
    db = Agent().db
    folder = Path("acceptance_v2")
    raw = folder / "raw"
    raw.mkdir(exist_ok=True)
    sid = "6e029f8631f84d93"
    jobs = db.rows("select * from jobs where sid=? order by created", sid)[:12]
    assert [j["question"] for j in jobs[:11]] == questions
    assert questions[:7] == json.loads(
        Path("acceptance_v1/6bbad230faaf4ac8/questions.json").read_text()
    )
    jobs.append(db.job(json.loads((folder / "http.json").read_text())["id"]))
    table = []
    calls = []
    tools = []
    experiments = []
    hashes = []
    outcomes = []
    text = [
        "# 真实会话与正式回答",
        "前十一问按原顺序。第十二项为修订后追加的 CLI 留出复验。第十三项为独立 HTTP 理论回归。模型原始消息和未核验的公开判断仅供审计，见各项原始 JSON。",
    ]
    for i, j in enumerate(jobs, 1):
        k = j["id"]
        ev = db.events(k)
        u = db.usage(k)
        path = db.root / k / "audit.json"
        audit = json.loads(path.read_text())
        assert audit["job"] == j and audit["events"] == ev and not u["pending"]
        shutil.copyfile(path, raw / (k + ".json"))
        d = {e["data"]["call"]: e["data"] for e in ev if e["kind"] == "decision"}
        for e in ev:
            x = e["data"]
            if e["kind"] == "response":
                calls.append(
                    dict(
                        turn=i,
                        job=k,
                        request=x["request"],
                        model=x["model"],
                        response=x["id"],
                        tokens=x["usage"]["total_tokens"],
                        finish=x["finish"],
                    )
                )
            if e["kind"] == "feedback":
                decision = d[x["call"]]
                if not (isinstance(x["result"], dict) and "error" in x["result"]):
                    check_theory_call(decision["tool"], decision["args"], x["result"])
                tools.append(dict(turn=i, job=k, decision=decision, feedback=x))
            if e["kind"] in (
                "verification_rejected",
                "verified",
                "holdout_lock",
                "refinement",
                "failed_simulation",
            ):
                outcomes.append(dict(turn=i, job=k, event=e["kind"], data=x))
        records = audit["experiments"]
        text.extend(
            [
                f"## {i} · {j['state']} · {k}",
                j["question"],
                f"[原始审计](raw/{k}.json) · [当时导出的报告](../results/{k}/report.md) · {u['calls']} 次请求 · {u['tokens']} Token",
                j["answer"],
            ]
        )
        for r in records:
            m = verify(db, j["sid"], r["id"], k, j["opts"]["contract"]["goal"]["id"])
            assert r["data"] == m
            eid = m["id"]
            experiments.append(
                dict(
                    turn=i,
                    job=k,
                    id=eid,
                    role=m["role"],
                    source=m["source"],
                    parent=m["parent"],
                    goal=m["objective"]["id"],
                    **m["config"],
                    **{
                        key: m["features"].get(key)
                        for key in (
                            "count",
                            "circularity",
                            "area_cv",
                            "nn_cv",
                            "fraction",
                        )
                    },
                    residual=m["residual"],
                    steady=m["steady"],
                    flagged=m["flagged"],
                    loss=m["score"]["loss"],
                    folder="results/" + eid,
                )
            )
            text.append(
                f"{eid} · [斑图](../results/{eid}/pattern.png) · [演化](../results/{eid}/evolution.gif) · [原始矩阵](../results/{eid}/fields.npz) · [计算结果](../results/{eid}/result.json)"
            )
        for e in ev:
            if e["kind"] == "sealed":
                for name, sha in e["data"]["files"].items():
                    hashes.append(f"{sha}  results/{e['data']['id']}/{name}")
        table.append(
            dict(
                turn=i,
                job=k,
                state=j["state"],
                goal=j["opts"]["contract"]["goal"]["id"],
                tools=len(d),
                pde=len(records),
                flagged=sum(r["data"]["flagged"] for r in records),
                steady=sum(r["data"]["steady"] for r in records),
                **u,
            )
        )
    for file, rows in [
        ("summary", table),
        ("calls", calls),
        ("experiments", experiments),
    ]:
        with (folder / (file + ".csv")).open("w", newline="") as fp:
            writer = csv.DictWriter(fp, rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    for name, data in [("tools", tools), ("verdicts", outcomes)]:
        (folder / (name + ".json")).write_text(dump(data))
    (folder / "TRANSCRIPT.md").write_text("\n\n".join(text))
    (folder / "field_files.sha256").write_text("\n".join(hashes) + "\n")
    (folder / "audit.sha256").write_text(
        "".join(f"{checksum(p)}  {p}\n" for p in sorted(raw.glob("*.json")))
    )
    for sub in (table[:11], table[11:], table):
        print(
            {
                k: sum(r[k] for r in sub)
                for k in "calls tokens cny tools pde flagged steady".split()
            }
        )
    print(Counter(r["model"] for r in calls))
    print(Counter(m["role"] for m in experiments))
    assert len(calls) == sum(r["calls"] for r in table) and all(
        e["model"] == "deepseek-flash" for e in calls
    )
    assert not {m["seed"] for m in experiments if m["role"] == "holdout"} & {
        m["seed"] for m in experiments if m["role"] in ("validation", "search")
    }


if __name__ == "__main__":
    run()
