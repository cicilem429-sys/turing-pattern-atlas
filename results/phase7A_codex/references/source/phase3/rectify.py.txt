"""Apply the frozen joint criterion to ALL stored responses with no database edits."""

import json

from patternagent.tools import TOOLS
from patternagent.verdict import conclude
from phase3.analyse import load
from phase3.live import ROOT, agent


def run():
    d = agent().db
    result = []
    for j in load("jobs.json"):
        if j["mode"] != "verify":
            continue
        job = d.job(j["job"])
        raw = job["messages"][-1]["content"]
        state, answer, check = conclude(d, job, raw, TOOLS)
        original = next(
            e["data"] for e in d.events(j["job"]) if e["kind"] == "verified"
        )
        x = next(x for x in load("summary.json") if x["name"] == j["name"])
        assert (
            check["recommended"] == x["robust"]
            and check["review"]["holdout"]["success"] == x["hits"] / 5
        )
        result.append(
            dict(
                task=j["name"],
                job=j["job"],
                raw_rate=original["review"]["holdout"]["success"],
                joint_rate=x["hits"] / 5,
                raw_recommended=original["recommended"],
                review=check,
                corrected=answer,
            )
        )
        print(j["name"], result[-1]["raw_rate"], x["hits"] / 5)
    (ROOT / "checks" / "corrected.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    run()
