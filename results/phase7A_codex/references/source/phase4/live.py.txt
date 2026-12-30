"""Isolated research panel using PatternAgent's native function-calling loop, store and provider."""

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from patternagent import Agent
from patternagent.provider import config
from patternagent.search import suggest
from patternagent.spot_protocol import BOUNDS
from patternagent.storage import uid
from patternagent.theory import theory
from phase4.core import R, dump, goal, run, save, sha, stats


def agent():
    a = Agent(R / "db")
    a.db.ceiling = 15.0
    return a


def brief(f):
    return {
        k: round(f[k], 5) if f.get(k) is not None else None
        for k in (
            "count",
            "area",
            "nn",
            "area_cv",
            "nn_cv",
            "circularity",
            "impurity",
            "fraction",
            "wavelength",
        )
    }


def compact(v):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, dict):
        return {k: compact(x) for k, x in v.items()}
    if isinstance(v, list):
        return [compact(x) for x in v]
    return v


num = dict(type="number")
arr = dict(type="array", items=num)
pts = dict(type="array", items=arr)
string = dict(type="string")


def spec(name, desc, **args):
    args["reason"] = string
    return None, dict(
        type="function",
        function=dict(
            name=name,
            description=desc,
            parameters=dict(type="object", properties=args, required=["reason"]),
        ),
    )


def merit(x):
    return (not x["hit"], x["loss"])


def choose(rows):
    ok = [x for x in rows if not x["flag"]]
    return min(ok, key=merit) if ok else None


class Panel:
    def __init__(self, name, cap, seeds, img=None, k=None, bounds=BOUNDS, opt=None):
        self.name, self.cap, self.seeds, self.img, self.k, self.bounds, self.opt = (
            name,
            cap,
            seeds,
            img,
            k,
            bounds,
            opt or {},
        )
        self.rows = []
        self.g = {}
        self.extra = {}
        self.lock = None
        self.analyzed = False
        self.registry = {
            n: spec(n, d, **args)
            for n, d, args in [
                (
                    "theory",
                    "给出points=[[a,b,d],...]最多10组平衡、图灵带、有限域主导波长与增长率。",
                    dict(points=pts),
                ),
                (
                    "experiment",
                    "指定points=[[a,b,d],...]，或选method=random/local/bayes/grid，n为本批候选数，可给bounds=[[amin,amax],[bmin,bmax],[dmin,dmax]]，prior=true启用图灵过滤，wavelength为可选波长过滤。返回顺序与实际计算一致，hits为本候选达标初值数。",
                    dict(
                        points=pts,
                        method=string,
                        n=dict(type="integer"),
                        bounds=pts,
                        prior=dict(type="boolean"),
                        wavelength=num,
                    ),
                ),
            ]
        }
        if img:
            self.registry["image"] = spec(
                "image", "读取本次匿名灰度目标图的斑点特征和频谱。"
            )

    def add(self, name, fn, desc, **args):
        self.extra[name] = fn
        self.registry[name] = spec(name, desc, **args)

    def run(self, name, args, call):
        self.db.log(self.j, "decision", dict(tool=name, args=args, call=call))
        p = {k: v for k, v in args.items() if k != "reason"}
        if name in self.extra:
            return self.extra[name](**p)
        if name == "image":
            self.analyzed = True
            f = goal(R / self.img)["targets"]
            return compact(f)
        if name == "theory":
            return compact([theory(*t) for t in p.get("points", [])[:10]])
        if self.img and not self.analyzed:
            raise ValueError("先调用image")
        room = self.cap - len(self.rows)
        if room <= 0:
            raise ValueError("实验结束，请提交")
        out = []
        points = p.get("points", [])
        box = np.array(p.get("bounds", self.bounds))
        limits = np.array(self.bounds)
        if (
            box.shape != (3, 2)
            or np.any(box[:, 0] < limits[:, 0])
            or np.any(box[:, 1] > limits[:, 1])
        ):
            raise ValueError("范围越界")
        for i in range(min(room, len(points) or int(p.get("n", 4)))):
            past = [(x["theta"], x["risk"]) for x in self.rows if not x["flag"]]
            t = (
                points[i]
                if points
                else suggest(
                    p.get("method", "random"),
                    box,
                    4,
                    80000 + self.seeds[0] + len(self.rows),
                    past,
                    p.get("prior", True),
                    p.get("wavelength"),
                )
            )
            t = list(map(float, t))
            if len(t) != 3 or not all(
                lo <= a <= h for a, (lo, h) in zip(t, self.bounds)
            ):
                raise ValueError("参数越界，已完成部分保留")
            rows = []
            for seed in self.seeds:
                eid = uid()
                r = run((f"fields/{eid}", t, seed, self.img, self.k, self.opt))
                r.update(id=eid, job=self.j, sid=self.sid)
                self.db.save(
                    self.j,
                    self.sid,
                    call,
                    len(rows) + i * len(self.seeds),
                    r,
                    dict(id=eid, hash=r.get("digest")),
                )
                rows.append(r)
            s = stats(rows)
            x = dict(
                index=len(self.rows) + 1,
                theta=t,
                flag=any(r["flag"] for r in rows),
                **s,
                ids=[r["id"] for r in rows],
                rows=rows,
                loss=s["mean"],
                hit=s["hits"] > len(rows) / 2,
            )
            self.rows.append(x)
            out.append(
                dict(
                    index=x["index"],
                    theta=t,
                    flag=x["flag"],
                    **s,
                    ssim=rows[0].get("ssim"),
                    first=brief(rows[0].get("f", {})),
                )
            )
            save("logs/" + self.name + ".rows.json", self.rows)
        return compact(dict(results=out, remaining=self.cap - len(self.rows)))

    def judge(self, db, job, raw, allowed):
        if self.cap and not self.rows:
            raise ValueError("先实际求解")
        if self.img and not self.analyzed:
            raise ValueError("缺目标图测量")
        reg = {r["data"]["id"]: r["data"] for r in db.experiments(self.sid)}
        for x in self.rows:
            for r in x["rows"]:
                assert reg[r["id"]] == r
                if not r.get("error"):
                    assert sha(R / r["path"] / "end.npz") == r["digest"]
        rec = dict(
            n=len(self.rows), verified_ids=[i for x in self.rows for i in x["ids"]]
        )
        if self.cap:
            try:
                i = int(
                    json.loads(raw.strip().removeprefix("```json").removesuffix("```"))[
                        "index"
                    ]
                )
            except Exception:
                raise ValueError("请只返回JSON，index为当前候选序号，analysis为分析")
            if not 1 <= i <= len(self.rows) or self.rows[i - 1]["flag"]:
                raise ValueError("缺少本轮无告警候选")
            self.lock = i
            rec.update(model_index=i)
        return "verified", dump(rec), rec

    def ask(self, q, system="", prior=None):
        a = agent()
        self.db = a.db
        self.sid = getattr(self, "sid", None) or a.create_session(self.name)
        image = a.upload(R / self.img) if self.img else None
        if image:
            assert np.array_equal(
                np.asarray(
                    __import__("PIL.Image", fromlist=["open"]).open(R / self.img)
                ),
                np.asarray(
                    __import__("PIL.Image", fromlist=["open"]).open(a.db.root / image)
                ),
            )
        opts = dict(
            variant="math",
            model=config()[2],
            calls=0,
            tokens=0,
            cny=15,
            cap=self.cap,
            seeds=self.seeds,
            bounds=self.bounds,
            k=self.k,
        )
        msg = (
            "你是PatternAgent数学研究智能体。Schnakenberg二维零通量,L40,T300。每次工具给简短reason。模型解释仅作猜想，禁止编造数据。"
            + system
        )
        if self.cap:
            msg += f"总候选上限{self.cap}，范围{self.bounds}。自主分批，读取反馈再调整。flag=true有离散告警不得选。终答只返回JSON对象，index为本次推荐的候选序号，analysis给研究解释、猜想和局限。"
        msgs = (
            prior or getattr(self, "msgs", None) or [dict(role="system", content=msg)]
        )
        msgs.append(dict(role="user", content=q))
        self.j = a.db.start(self.sid, q, image, opts, msgs)
        start = time.time()
        try:
            a.loop(a.db.job(self.j), panel=self)
        except Exception as e:
            a.db.update(self.j, state="failed", error=str(e)[:240])
            print(self.name, type(e).__name__, str(e)[:140], flush=True)
        job = a.db.job(self.j)
        self.msgs = job["messages"]
        save(
            f"logs/{self.name}-{self.j}.json",
            dict(
                job=job,
                events=a.db.events(self.j),
                seconds=time.time() - start,
                usage=a.db.usage(self.j),
                schema=self.registry,
            ),
        )
        print(
            self.name,
            self.j,
            job["state"],
            len(self.rows),
            self.lock,
            a.db.usage(self.j),
            str(self.msgs[-1].get("content"))[:260],
            flush=True,
        )


def det(n):
    panel = Panel("det" + n, 24, [610001], f"blind/{n}.png")
    panel.ask(
        "请调用image分析我上传的匿名目标，自主反演Schnakenberg参数。固定与目标相同的随机扰动函数，平衡态随参数变化。先匹配特征，兼顾SSIM，至少两批，根据结果改进，充分利用24点，先联合达标再最小损失。给出你的调整依据及非唯一性猜想。",
        "第三阶段发现图灵波长λ对应经验斑数1.5542×1600/λ²，有相同λ不同斑数反例。图像损失含几何与频谱，达标要求损失≤.15，数量相对误差≤.15，杂质≤.1，无告警。",
    )
    if panel.rows:
        b = choose(panel.rows)
        save("locks/B" + n + ".json", dict(selected=b, agent=panel.lock))


def group(fn, names, n=4):
    with ProcessPoolExecutor(n) as pool:
        list(pool.map(fn, names))


if __name__ == "__main__":
    group(det, sys.argv[1])
