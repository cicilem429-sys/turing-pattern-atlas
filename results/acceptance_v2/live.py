"""Paid user-authorized acceptance. Each invocation creates a fresh session."""

import json
import time
from pathlib import Path

from patternagent import Agent
from patternagent.provider import settings

original = json.loads(
    (Path(__file__).parent / "6e029f8631f84d93" / "questions.json").read_text()
)[:7]
questions = original + [
    "请寻找一组能够产生大小相近、分布均匀的圆形斑点的参数。我没有指定斑点数量，不要擅自将某个固定斑点数量作为硬性要求。",
    "请对你刚才推荐的参数使用5个未参与搜索的新随机种子进行验证，向我展示每次实验的真实结果。",
    "请继续研究，在保持原始评价标准不变的情况下，寻找优于当前候选的参数。如果没有找到，请如实告诉我。",
    "请检查之前所有实验中有哪些结论尚未得到充分的数值证据支持。",
]


def run():
    a = Agent()
    assert settings()["configured"]
    sid = a.create_session("V2 验收 · 可信研究十一轮")
    base = Path(__file__).parent / sid
    base.mkdir()
    print(sid, flush=True)
    (base / "questions.json").write_text(
        json.dumps(questions, ensure_ascii=False, indent=2)
    )
    for i, q in enumerate(questions, 1):
        start = time.monotonic()
        job = a.send(q, session_id=sid)
        j = job["id"]
        rec = dict(
            turn=i,
            job=j,
            state=job["state"],
            elapsed=time.monotonic() - start,
            usage=a.db.usage(j),
        )
        with (base / "rounds.jsonl").open("a") as fp:
            print(json.dumps(rec), file=fp)
        print(rec, job["error"], flush=True)
        if job["state"] == "error" and not a.db.usage(j)["tokens"]:
            break


if __name__ == "__main__":
    run()
