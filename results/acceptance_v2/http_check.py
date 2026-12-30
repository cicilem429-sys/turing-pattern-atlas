"""Real HTTP readback plus one authorized theory request."""

import json
import time
from pathlib import Path

import httpx

from acceptance_v2.live import questions


def run():
    with httpx.Client(
        base_url="http://127.0.0.1:8765", trust_env=False, timeout=60
    ) as c:
        assert "PatternAgent" in c.get("/").raise_for_status().text
        sid = "6e029f8631f84d93"
        jobs = c.get("/api/sessions/" + sid).raise_for_status().json()
        assert [x["question"] for x in jobs[:11]] == questions
        assert (
            c.get("/files/" + jobs[8]["id"] + "/report.md")
            .raise_for_status()
            .text.find("74ded1c2a0af4aa1")
            >= 0
        )
        res = (
            c.post("/api/chat", data=dict(message=questions[1]))
            .raise_for_status()
            .json()
        )
        url = "/api/tasks/" + res["id"]
        while True:
            j = c.get(url).raise_for_status().json()
            if j["state"] != "running":
                break
            time.sleep(0.4)
        res.update(
            state=j["state"],
            usage=j["usage"],
            verified_band="0.2<" in j["answer"],
            readback=len(jobs),
        )
        print(res)
        Path("acceptance_v2/http.json").write_text(json.dumps(res))


if __name__ == "__main__":
    run()
