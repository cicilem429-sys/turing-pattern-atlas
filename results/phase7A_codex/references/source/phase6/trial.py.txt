"""One isolated run with durable receipts. Same solver, measurements and stop rules."""

import time, json, sys, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from patternagent import Agent
from patternagent.provider import config, APIError
from patternagent.storage import BudgetError
from phase4.live import spec, pts, string, compact
from phase6.core import R, goal, run, load, save, sha, dump
from phase6.design import BOUNDS, pool, grid, ranked, prior, propose, MODEL

SYS = """你是PatternAgent。研究Schnakenberg二维反应扩散系统，边长40、零通量、96²、T300、dt=.05、平衡态附近同一微扰实现。参数范围a=[.02,.40],b=[.6,1.8],d=[8,65]。只能使用本会话工具与实际反馈。自主规划，各工具reason用一句话记录研究依据或变化，不要私有思维链。分批实验，每批建议4至6点，每批后分析决定下一步。可提前停止，说明原因。flag=true不得选，优先联合达标再最低损失。终答只给JSON对象，index为推荐的实际序号整数，analysis为简短依据和局限，不得捏造实测结果。"""
Q = "请在当前数学模型和计算预算下，自主寻找能够满足所给目标图案特征的方程参数。请根据实际实验结果调整研究策略，并在预算耗尽或认为搜索完成时提交推荐候选。"


def getagent():
    a = Agent(R / "db")
    a.db.ceiling = 20
    return a


def stopped():
    return (R / "STOP").exists()


def best(rows):
    valid = [r for r in rows if not r["flag"]]
    return min(valid, key=lambda r: (not r["hit"], r["loss"])) if valid else None


def feedback(r):
    f = r.get("f", {})
    return compact(
        dict(
            i=r["i"],
            theta=r["theta"],
            N=r["N"],
            loss=r["loss"],
            flag=r["flag"],
            hit=r["hit"],
            error=r.get("error"),
            ssim=r.get("ssim"),
            **{
                k: f.get(k)
                for k in [
                    "area",
                    "nn",
                    "area_cv",
                    "nn_cv",
                    "impurity",
                    "circularity",
                    "fraction",
                ]
            },
        )
    )


ACTIONS = ["pred", "space", "local", "bayes", "random"]


def schedule(m, rows):
    i = len(rows)
    if i < 4:
        return "pred" if i == 0 else "space"
    if m == "S1":
        return ["bayes", "local", "pred", "bayes", "space", "bayes", "local", "random"][
            (i - 4) % 8
        ]
    y = [r["penalty"] for r in rows]
    if min(y) >= 0.99:
        return "space" if i % 2 else "pred"
    if y[-1] < min(y[:-1]) - 0.002:
        return "local"
    stall = i - 1 - int(np.argmin(y))
    if stall >= 4:
        return ["space", "pred", "bayes", "random"][stall % 4]
    return "bayes"


class Pause(Exception):
    pass


class Trial:
    def __init__(self, c):
        self.c = c
        self.name = c["name"]
        self.dir = R / "runs" / self.name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.m = c["method"]
        self.g = {}
        self.objective = goal(R / c["img"] if c["img"] else None, c["k"])
        self.K = self.objective["targets"]["count"]
        self.rows = []
        self.pools = {}
        self.tc = 0
        self.lock = None
        self.t0 = time.time()
        self.strict = self.m[0] == "S"
        self.level = 2 if self.strict else int(self.m[1])
        self.has = self.level > 0
        props = dict(
            method=dict(
                type="string", enum=ACTIONS[1:] + (["pred"] if self.level == 2 else [])
            ),
            n=dict(type="integer"),
            points=pts,
            bounds=pts,
        )
        if self.has:
            props.update(screened=dict(type="boolean"))
        self.registry = {
            "history": spec("history", "本任务已算点"),
            "search": spec(
                "search",
                "指定points=[[a,b,d],...]或method和本批数量n。bayes全历史GP-EI，首四点空间填充，space最大最小距离，local靠近最优，random随机。可用bounds=[[a低,a高],[b低,b高],[d低,d高]]限制普通搜索。"
                + ("screened=true用理论池，不可同时用bounds。" if self.has else ""),
                **props,
            ),
        }
        if self.has:
            desc = "查询下一步经典图灵且增长率至少.03的池预览a,b,d,g,波长。可另传至多3个points查询平衡态、雅可比、允许模态、失稳带、色散关系。"
            if self.level == 2:
                desc += (
                    "预览另附斑数预测，按与目标数量差排序。pred取首位。回归变量和含截距系数"
                    + str([MODEL["cols"], MODEL["coef"]])
                )
            self.registry["prior"] = spec("prior", desc, points=pts)
        if self.strict:
            self.registry = {
                "act": spec(
                    "act",
                    "只能一次选一个动作。pred取数量预测最接近点，space最大最小距离，local靠近最优，bayes全历史GP-EI，random随机。step为下一步序号。",
                    step=dict(type="integer"),
                    method=dict(type="string", enum=ACTIONS),
                )
            }
            self.registry["act"][1]["function"]["parameters"]["required"] = [
                "reason",
                "step",
                "method",
            ]
        for i in range(1, c["cap"] + 1):
            p = self.dir / f"{i:02d}/receipt.json"
            if p.exists():
                self.rows.append(load(p))
            else:
                break

    def candidates(self, i, focus):
        if (i, focus) not in self.pools:
            t = time.perf_counter()
            p = pool(self.c["rng"], i)
            if focus:
                idx, pred, g, w = ranked(p, self.K, self.level)
                assert len(idx) == 64
                cols = [p[idx], g, w] + ([pred] if pred is not None else [])
                self.pools[i, focus] = (p[idx], np.column_stack(cols)[:8].tolist())
            else:
                self.pools[i, focus] = (p[:64], None)
            self.tc += time.perf_counter() - t
        return self.pools[i, focus]

    def step(self, t, log, call):
        if stopped():
            raise Pause
        i = len(self.rows) + 1
        if i > self.c["cap"]:
            raise ValueError("预算已用完，请提交")
        if not len(t) == 3 or not all(
            lo <= float(a) <= hi for a, (lo, hi) in zip(t, BOUNDS)
        ):
            raise ValueError("参数越界，已完成点仍计费")
        path = str((self.dir / f"{i:02d}").relative_to(R))
        pending = self.dir / f"{i:02d}/start.json"
        if pending.exists():
            z = load(pending)
            t = z["theta"]
            log = z["log"]
        else:
            save(pending, dict(theta=t, log=log, call=call))
        r = run((path, t, self.c["seed"], self.c["img"], self.c["k"]))
        r.update(
            i=i,
            penalty=1 if r["flag"] else r["loss"],
            call=call,
            log=log,
            id=self.name + f"_{i:02d}",
        )
        save(self.dir / f"{i:02d}/receipt.json", r)
        self.rows.append(r)
        if self.m.startswith("B") or self.m == "S3" and call != "startup":
            self.register(r)
        return r

    def register(self, r):
        self.db.save(
            self.j,
            self.sid,
            r["call"],
            r["i"],
            r,
            dict(id=r["id"], hash=r.get("digest")),
        )

    def run(self, name, args, call):
        if stopped():
            raise Pause
        self.db.log(self.j, "decision", dict(tool=name, args=args, call=call))
        if any(
            args.get(k) != None
            and (
                not isinstance(args[k], list)
                or any(
                    not isinstance(p, list)
                    or not all(type(x) in [int, float] for x in p)
                    for p in args[k]
                )
            )
            for k in ["bounds", "points"]
        ):
            raise ValueError("需数值二维数组")
        if "n" in args and type(args["n"]) != int:
            raise ValueError("n须为整数")
        if self.strict:
            existing = [r for r in self.rows if r["call"] == call]
            if existing:
                return self.after(existing[0])
            msg = next(
                m
                for m in reversed(self.db.job(self.j)["messages"])
                if m["role"] == "assistant"
            )
            i = len(self.rows)
            if (
                len(msg.get("tool_calls", [])) != 1
                or set(args) != {"step", "method", "reason"}
                or args["step"] != i + 1
                or args["method"] not in ACTIONS
                or i >= self.c["cap"]
            ):
                raise ValueError(
                    f"每次只选一个合法动作，已做{i}步，预算{self.c['cap']}，用完请总结"
                )
            return self.after(self.auto(args["method"], call))
        if name == "history":
            return [feedback(r) for r in self.rows]
        i = len(self.rows)
        if name == "prior" and self.has:
            start = time.perf_counter()
            data = [
                prior(t, self.level)
                for t in args.get("points", [])[:3]
                if len(t) == 3 and all(lo <= x <= hi for x, (lo, hi) in zip(t, BOUNDS))
            ]
            self.tc += time.perf_counter() - start
            return compact(
                dict(
                    preview=self.candidates(i, True)[1] if i < self.c["cap"] else [],
                    math=data,
                )
            )
        if name != "search":
            raise ValueError("工具不可用")
        if not set(args) <= set(
            self.registry[name][1]["function"]["parameters"]["properties"]
        ):
            raise ValueError("不支持的参数")
        points = args.get("points", [])
        method = args.get("method", "random")
        if (
            method
            not in self.registry[name][1]["function"]["parameters"]["properties"][
                "method"
            ]["enum"]
        ):
            raise ValueError("无此算法")
        prior_rows = [x for x in self.rows if x["call"] == call]
        if i >= self.c["cap"] and not prior_rows:
            raise ValueError("用完预算，请提交")
        n = len(points) or int(args.get("n", 4))
        if n <= 0:
            raise ValueError("批量须为正")
        out = [feedback(x) for x in prior_rows]
        for h in range(len(out), min(n, self.c["cap"] - i + len(out))):
            i = len(self.rows)
            if points:
                t, log = points[h], dict(method="direct")
            else:
                focus = self.has and (args.get("screened", False) or method == "pred")
                P, _ = self.candidates(i, focus)
                t, log = propose(
                    P, self.rows, method, self.c["rng"] + i, focus, args.get("bounds")
                )
            out.append(feedback(self.step(t, log, call)))
        return dict(results=out, remaining=self.c["cap"] - len(self.rows))

    def auto(self, act, call):
        i = len(self.rows)
        P, _ = self.candidates(i, self.has)
        t, log = propose(P, self.rows, act, self.c["rng"] + i, self.has)
        return self.step(t, log, call)

    def after(self, r):
        i = r["i"]
        return dict(
            actual=feedback(r), next_step=i + 1 if i < self.c["cap"] else "结束，请总结"
        )

    def judge(self, db, job, raw, allowed):
        if self.strict:
            if len(self.rows) < self.c["cap"]:
                raise ValueError(f"尚有预算，下一步{len(self.rows) + 1}")
            x = best(self.rows)
            self.lock = x["i"] if x else None
            return "verified", dump(dict(i=self.lock)), dict(index=self.lock)

        try:
            obj = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))
            i = obj["index"]
            if (
                type(i) != int
                or not 1 <= i <= len(self.rows)
                or self.rows[i - 1]["flag"]
            ):
                raise ValueError
        except Exception:
            raise ValueError("请按JSON格式提交本轮无告警整数序号 index 和 analysis")
        assert self.rows == [r["data"] for r in db.experiments(self.sid)]
        self.lock = i
        return "verified", dump(feedback(self.rows[i - 1])), dict(index=i)

    def live(self):
        a = getagent()
        self.db = a.db
        if self.strict:
            provider = a.provider
            panel = self

            class OneAction:
                def request(self, payload):
                    choice = (
                        {"type": "function", "function": {"name": "act"}}
                        if len(panel.rows) < panel.c["cap"]
                        else "none"
                    )
                    panel.db.log(
                        panel.j,
                        "constraint",
                        dict(choice=choice, completed=len(panel.rows)),
                    )
                    return provider.request(dict(payload, tool_choice=choice))

            a.provider = OneAction()
        link = self.dir / "link.json"
        if link.exists():
            self.j = load(link)["job"]
            job = self.db.job(self.j)
            self.sid = job["sid"]
            for r in self.rows[
                (4 if self.strict else 0) + len(self.db.experiments(self.sid)) :
            ]:
                self.register(r)
            if job["state"] == "verified":
                self.lock = json.loads(job["answer"])["i"]
            elif job["state"] == "running":
                a.loop(job, panel=self)
        else:
            self.sid = a.create_session(self.name)
            cfg = self.c
            img = a.upload(R / cfg["img"]) if cfg["img"] else None
            goaltext = (
                "匿名图片目标特征"
                + dump(compact(self.objective["targets"]))
                + "；损失为数量3、径向谱2、面积/间距/圆度/两个CV/前景比例/杂质各1加权平均，联合要求数量误差≤15%、杂质≤.10、损失≤.15。"
                if img
                else f"约{self.K}个大小相近分布均匀的圆斑，损失权重数量50、圆度15、两CV各12.5、杂质10。数量相对误差≤10%、圆度≥.82、面积CV≤.30、间距CV≤.22、杂质≤.1、损失≤.15才联合达标。"
            )
            q = Q + goaltext + f"本次最多{cfg['cap']}个点，固定扰动编号{cfg['seed']}。"
            sysmsg = SYS
            if self.strict:
                sysmsg = (
                    SYS.split("分批")[0]
                    + "你只负责逐步调度。每轮只调一次act，收到结果后再决策，不得并行，不得提前停止。预算耗尽后直接简短分析结果。统一程序自动推荐。每步共享64点来自512点筛选池，经典图灵且增长率至少.03，按第四阶段回归预测数量偏差排序。"
                )
                q += "前4点已由公共算法完成，第5步开始由你调度。" + dump(
                    [feedback(r) for r in self.rows[:4]]
                )
            if cfg.get("unknown"):
                q += "此编号为独立探索扰动，目标扰动未知，重视特征。"
            if cfg.get("question"):
                q = (
                    cfg["question"]
                    + f"最多{cfg['cap']}次PDE，记录可检验猜想，分批求解，终答JSON index与analysis。"
                )
            opts = dict(
                model="deepseek-flash", tokens=0, calls=0, cny=20.0, variant="math"
            )
            assert config()[2] == opts["model"]
            self.j = self.db.start(
                self.sid,
                q,
                img,
                opts,
                [dict(role="system", content=sysmsg), dict(role="user", content=q)],
            )
            save(link, dict(job=self.j))
            a.loop(self.db.job(self.j), panel=self)

    def solve(self):
        if (self.dir / "final.json").exists():
            return
        if stopped():
            raise Pause
        c = self.c
        save(self.dir / "status.json", dict(state="running", config=c))
        if self.strict:
            while len(self.rows) < 4:
                self.auto(schedule(self.m, self.rows), "startup")
        err = None
        usage = {}
        job = None
        if self.m.startswith("B") or self.m == "S3":
            try:
                self.live()
            except (APIError, BudgetError) as e:
                err = str(e)
                self.db.update(self.j, state="failed", error=err)
            job = self.db.job(self.j)
            usage = self.db.usage(self.j)
            save(
                self.dir / "audit.json",
                dict(
                    job=job,
                    events=self.db.events(self.j),
                    schema=self.registry,
                    usage=usage,
                ),
            )
        else:
            while len(self.rows) < c["cap"]:
                self.auto(
                    schedule(self.m, self.rows) if self.strict else "bayes", "python"
                )
            x = best(self.rows)
            self.lock = x["i"] if x else None
        if self.strict:
            self.lock = (
                (best(self.rows) or {}).get("i") if len(self.rows) == c["cap"] else None
            )
        final = dict(
            config=c,
            state="completed"
            if self.lock and (not self.strict or len(self.rows) == c["cap"])
            else "failed",
            error=err,
            elapsed=time.time() - self.t0,
            candidate_s=self.tc,
            usage=usage,
            index=self.lock,
            rows=self.rows,
            job=self.j if job else None,
        )
        save(self.dir / "final.json", final)
        save(self.dir / "status.json", dict(state=final["state"]))
        print(
            self.name,
            final["state"],
            len(self.rows),
            round(final["elapsed"], 2),
            usage,
            flush=True,
        )


def worker(c):
    try:
        Trial(c).solve()
    except Pause:
        return


def launch(tasks, n=9):
    getagent()
    with ProcessPoolExecutor(n) as ex:
        list(ex.map(worker, tasks))
