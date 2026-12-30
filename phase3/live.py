"""Paid research driver. Only messages, frozen protocol, receipt logging and session isolation."""

import json
import sys
import time
from pathlib import Path

from patternagent import Agent
from patternagent.media import dump

ROOT = Path(__file__).resolve().parent
MAP = """请你自主研究 Schnakenberg 反应扩散方程中，参数 a、b、d 与最终斑点数量、斑点大小和斑点间距之间可能存在的数学关系。

请先利用已有数学理论分析，再自主设计小规模数值实验，根据实验结果逐步调整研究策略。

请特别研究主导空间波长是否能够帮助预测斑点数量。

请记录你的研究假设、工具调用、参数选择依据、实际实验结果和仍然无法确定的问题。"""
IMAGE = "请分析我上传的目标图案，自主寻找能够产生类似图案的Schnakenberg 反应扩散方程参数，并通过实际数值模拟验证。"
VALID = "请对刚才选定的候选进行独立复验，使用5个未参与搜索的新随机种子，按合同核查网格、时间步长和稳态，展示每次真实计算。"


def agent():
    a = Agent(ROOT / "data")
    a.db.ceiling = 10.0
    return a


def records(name):
    return [json.loads(t) for t in (ROOT / (name + ".jsonl")).read_text().splitlines()]


def send(name, mode="start", question=None):
    a = agent()
    path = ROOT / (name + ".jsonl")
    opts = dict(cny=10.0, calls=0, tokens=0)
    image = None
    if mode == "start":
        assert not path.exists()
        study = "map" if name == "map" else "inverse"
        opts.update(
            criteria=dict(reason="预实验协议 spot-3.0", study=study),
            pdes=32 if name == "map" else 60,
        )
        if name == "map":
            q = MAP
        elif name in "ABCDE":
            n = 10 + 5 * "ABCDE".index(name)
            q = f"寻找能够产生约{n}个大小相近、分布均匀的圆形斑点的参数。"
        else:
            q = IMAGE
            image = ROOT / "targets" / f"{name}.png"
        sid = a.create_session("第三阶段 · " + name)
    else:
        sid = records(name)[0]["sid"]
        if mode == "verify":
            assert len(records(name)) == 1
            q = VALID
            opts.update(pdes=20)
        else:
            assert name == "map"
            q = question
            opts.update(pdes=32)
    t = time.monotonic()
    j = a.send(q, sid, image, opts)
    k = j["id"]
    record = dict(
        name=name,
        mode=mode,
        sid=sid,
        job=k,
        state=j["state"],
        error=j["error"],
        elapsed=time.monotonic() - t,
        usage=a.db.usage(k),
    )
    with path.open("a") as f:
        print(dump(record), file=f)
    print(record, j["answer"][-420:], flush=True)
    return j


if __name__ == "__main__":
    send(*sys.argv[1:])
