"""Explicit paid acceptance driver. Run from project root via python -m acceptance_v1.seven."""
from pathlib import Path
import json,time
from patternagent import Agent
from patternagent.provider import settings

questions=[
'你好，请介绍你自己，以及你可以调用的数学工具。',
'请分析 Schnakenberg 方程在 a=0.1、b=0.9、d=10 时是否满足图灵失稳条件，并调用数学工具进行验证。',
'请自主选择至少三组不同的方程参数，进行数值模拟，并比较它们产生的斑图。',
'请根据上一轮实验结果，选择一个最值得继续研究的参数区域，并解释选择依据，继续开展实验。',
'请尝试寻找能够产生大小相近、分布均匀的圆形斑点的参数。',
'请对目前找到的最佳参数更换随机初始条件，验证结果是否具有鲁棒性。',
'请回顾我们之前进行了哪些实验，并根据已有结果提出一个值得进一步研究的数学猜想。']
base=Path(__file__).parent
def run():
    a=Agent()
    assert settings()['configured']
    sid=a.create_session('V1 验收 · 七轮自主研究')
    folder=base/sid
    folder.mkdir()
    print(sid,flush=True)
    (folder/'questions.json').write_text(json.dumps(questions,ensure_ascii=False,indent=2))
    for i,q in enumerate(questions,1):
        start=time.monotonic()
        job=a.send(q,session_id=sid)
        j=job['id']
        rec=dict(turn=i,job=j,state=job['state'],elapsed=time.monotonic()-start,usage=a.db.usage(j))
        with (folder/'rounds.jsonl').open('a') as fp:print(json.dumps(rec),file=fp)
        print(rec,job['error'],flush=True)
        if job['state']!='done':break
if __name__=='__main__':run()
