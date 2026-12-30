import time
from typing import Literal

import numpy as np
from pydantic import ConfigDict, Field, create_model

from . import theory as math
from .evidence import check, memory, review, seal, verify
from .features import read_target
from .goals import evaluate, extract
from .goals import theta as params
from .media import render
from .search import suggest
from .solver import solve
from .storage import BudgetError, uid

TOOLS = {}


def register(name, description, **fields):
    model = create_model(
        name,
        __config__=ConfigDict(extra="forbid", allow_inf_nan=False),
        reason=(str, Field(min_length=1, max_length=500)),
        **fields,
    )
    TOOLS[name] = (
        model,
        dict(
            type="function",
            function=dict(
                name=name,
                description=description + "。reason 填一句公开的决策依据或待验证假设。",
                parameters=model.model_json_schema(),
            ),
        ),
    )


AB = dict(a=(float, Field(gt=0, le=3)), b=(float, Field(gt=0, le=3)))
P = dict(**AB, d=(float, Field(gt=0, le=200)))
NUM = dict(
    n=(int, Field(64, ge=24, le=256)),
    dt=(float, 0.05),
    T=(float, 300),
    eps=(float, 0.01),
)
OBJ = dict(use_image=(bool, False))
ID = dict(experiment_id=(str, ...))
register("compute_equilibrium", "计算均匀平衡态", **AB)
register("compute_jacobian", "求反应项雅可比矩阵", **AB)
register("check_turing_conditions", "判断 ODE 稳定、失稳区间与有限域模态", **P)
register("predict_wavelength", "连续及有限域最快增长波长", **P)
register(
    "compute_dispersion_relation",
    "返回指定非负波数 k 的增长率",
    **P,
    k=(list[float], Field(min_length=1, max_length=100)),
)
register(
    "solve_pde",
    "模拟一组自选参数并评价。n=64 初筛，96 或 128 复核。T 为 dt 整数倍，dt≤0.1",
    **P,
    **NUM,
    **OBJ,
    extend_to=(float | None, None),
    seed=(int, Field(42, ge=0, le=999999)),
)
register(
    "analyze_target_image",
    "提取本轮或最近上传图像特征",
    polarity=(Literal["auto", "bright", "dark"], "auto"),
)
register("extract_pattern_features", "读取指定实验的斑图特征", **ID)
register(
    "compare_patterns", "用目标图或特征对比指定实验，图片需 use_image=true", **ID, **OBJ
)
register("evaluate_loss", "重算归一化损失与各项误差", **ID, **OBJ)
register(
    "run_parameter_search",
    "由算法在 bounds=[[a下,a上],[b下,b上],[d下,d上]] 中生成候选。prior 过滤图灵区并偏好目标波长。每次独立搜索",
    **NUM,
    **OBJ,
    method=(Literal["random", "grid", "local", "bayes"], ...),
    bounds=(list[list[float]], ...),
    trials=(int, Field(4, ge=1, le=24)),
    prior=(bool, False),
    seed=(int, Field(42, ge=0, le=999999)),
)
register(
    "test_robustness",
    "指定当前搜索实验ID或上轮候选ID。自动分配全新留出种子，按冻结终评条件执行，count 是种子数。review=true 同时复核固定验证种子、细网格及半步长",
    **ID,
    count=(int, Field(3, ge=2, le=20)),
    review=(bool, True),
)
register(
    "review_candidate",
    "在统一条件对指定候选做验证种子、细网格及半步长复核，不使用留出种子",
    **ID,
)
register(
    "compare_candidates",
    "指定本轮新搜索实验ID，自动与合同 baseline 在相同验证种子和终评条件配对重算",
    **ID,
)
register(
    "query_experiment_history",
    "查本会话的目标版本、已核验记录、同条件最低风险、失败和未验证任务、历史假设",
    limit=(int, Field(8, ge=1, le=30)),
)
register("visualize_results", "查看实际场、动画与数据文件", **ID)
register("export_report", "根据已登记实验生成本轮报告")


def brief(m):
    f = m["features"]
    return dict(
        id=m["id"],
        source=m["source"],
        config=m["config"],
        loss=round(m["score"]["loss"], 6),
        similarity=round(m["score"]["similarity"], 6),
        features={k: v for k, v in f.items() if k != "spectrum"},
        steady=m["steady"],
        objective=m["objective"]["id"],
        role=m["role"],
        flagged=m["flagged"],
        stage=m["stage"],
        residual=m["residual"],
        rate=m["rate"],
        turing=m["theory"]["turing"],
        dominant=m["theory"]["dominant"],
        linear=m["linear"],
        measured_mode=m.get("measured_mode", "未测"),
    )


class Toolkit:
    def __init__(self, db, job, check):
        self.db = db
        self.j = job["id"]
        self.sid = job["sid"]
        self.image = job["image"]
        self.check = check
        self.limit = job["opts"]["pdes"]
        self.c = job["opts"]["contract"]
        self.g = self.c["goal"]

    def run(self, name, args, call):
        g = self.g
        if set(args) & {"weights", "goal", "kind", "beta"}:
            raise ValueError(
                "评价目标、权重和风险系数已冻结。请省略这些参数，不允许跨版本比较"
            )
        p = TOOLS[name][0].model_validate(args).model_dump()
        reason = p.pop("reason")
        repeats = sum(
            r["data"]["call"] == call
            for r in self.db.rows(
                "select data from events where job=? and kind='decision'", self.j
            )
        )
        self.db.log(
            self.j,
            "decision",
            dict(call=call, tool=name, reason=reason, args=p, replay=repeats),
        )
        if name == "compute_equilibrium":
            return math.equilibrium(**p)
        if name == "compute_jacobian":
            return math.jacobian(**p).tolist()
        if name in ("check_turing_conditions", "predict_wavelength"):
            return math.theory(**p)
        if name == "compute_dispersion_relation":
            k = np.array(p.pop("k"))
            if k.min() < 0 or k.max() > 1000:
                raise ValueError("波数范围为 0 到 1000")
            return dict(k=k.tolist(), rate=math.growth(**p, mu=k * k).tolist())
        history = self.db.experiments(self.sid)
        if name == "query_experiment_history":
            h = memory(self.db, self.sid, g, p["limit"])
            if self.c["task"] in ("simulate", "search", "improve"):
                for rec in h["history"]:
                    rec.get("review", {}).pop("holdout", None)
            return h
        locks = self.db.rows(
            "select data from events where job=? and kind='holdout_lock'", self.j
        )
        if locks and name in (
            "solve_pde",
            "run_parameter_search",
            "review_candidate",
            "compare_candidates",
            "test_robustness",
        ):
            check(
                locks[0]["data"]["call"] == call
                and name == "test_robustness"
                and locks[0]["data"]["candidate"] == p["experiment_id"],
                "留出集已经开启，禁止继续调参、选择或比较。请提交已锁定候选的结论",
            )
        if name == "export_report":
            from .report import report

            report(self.db, self.j)
            return dict(file=f"{self.j}/report.md")
        if "experiment_id" in p:
            eid = p.pop("experiment_id")
            m = verify(self.db, self.sid, eid, goal=g["id"])
            check(
                m["job"] == self.j
                or self.db.rows(
                    "select id from jobs where id=? and state='verified'", m["job"]
                ),
                "历史任务未通过核验",
            )
            if (
                self.c["task"] in ("simulate", "search", "improve")
                and m["config"]["seed"] >= g["seeds"]["holdout"][0]
            ):
                raise ValueError("不可使用留出样本选参")
            if name == "extract_pattern_features":
                return m["features"]
            if name == "visualize_results":
                return dict(
                    files=[
                        eid + "/" + x
                        for x in (
                            "pattern.png",
                            "evolution.gif",
                            "fields.npz",
                            "result.json",
                        )
                    ]
                )
        if name == "analyze_target_image":
            if g.get("study") and p["polarity"] == "auto":
                p["polarity"] = "bright"
            check(self.image, "会话中没有目标图")
            check(p["polarity"] == g["polarity"], "目标图极性已冻结")
            return extract(read_target(self.db.root / self.image), g, True)
        if p.pop("use_image", False) and not self.image:
            raise ValueError("未上传图片")
        if name in ("compare_patterns", "evaluate_loss"):
            return evaluate(m["features"], g)
        existing = {
            r["idx"]: r["data"]
            for r in history
            if r["call_id"] == call and r["job"] == self.j
        }

        def budget(out):
            if g.get("study"):
                n = self.db.rows(
                    "select count(*) n from events where job=? and kind='attempt' and json_extract(data,'$.role')='search'",
                    self.j,
                )[0]["n"]
                out["remaining_search"] = g["search_cap"] - n
            return out

        def one(idx, cfg, source, role="search", parent=None):
            cfg = dict(cfg, steady_tol=g["steady_tol"])
            if idx in existing:
                return verify(self.db, self.sid, existing[idx]["id"], self.j, g["id"])
            if g.get("study") and role == "search":
                used = self.db.rows(
                    "select count(*) n from events where job=? and kind='attempt' and json_extract(data,'$.role')='search'",
                    self.j,
                )[0]["n"]
                check(used < g["search_cap"], "本轮探索预算已用尽，请提交已有证据")
                check(
                    all(lo <= cfg[k] <= h for k, (lo, h) in zip(P, g["bounds"])),
                    "请在冻结的范围内选参",
                )
            self.check()
            if (
                self.limit
                and len(
                    self.db.rows(
                        "SELECT id FROM events WHERE kind='attempt' AND job=?", self.j
                    )
                )
                >= self.limit
            ):
                raise BudgetError("已达 PDE 次数上限")
            last = 0

            def progress(frac):
                nonlocal last
                if time.monotonic() - last > 0.25:
                    self.check()
                    self.db.update(
                        self.j,
                        progress=f"实验正在执行 · {source} · 第 {idx + 1} 组 · {frac:.0%}",
                    )
                    last = time.monotonic()

            self.db.log(
                self.j,
                "attempt",
                dict(
                    call=call,
                    idx=idx,
                    source=source,
                    config=cfg,
                    replay=repeats,
                    role=role,
                ),
            )
            try:
                meta, x = solve(**cfg, progress=progress)
            except (ValueError, ArithmeticError) as exc:
                self.db.log(
                    self.j,
                    "failed_simulation",
                    dict(call=call, idx=idx, config=cfg, role=role, error=str(exc)),
                )
                raise
            f = extract(x["u"][-1], g)
            meta.update(
                id=uid(),
                source=source,
                features=f,
                objective=g,
                job=self.j,
                sid=self.sid,
                role=role,
                parent=parent,
                score=evaluate(f, g),
                target_image=self.image,
                reason=reason,
                request=args,
            )
            render(self.db.root / meta["id"], meta, x)
            self.db.save(self.j, self.sid, call, idx, meta, seal(self.db, meta))
            self.db.update(self.j, progress="实验已执行，待核验")
            return verify(self.db, self.sid, meta["id"], self.j, g["id"])

        def checked(idx, cfg, source, role="search", parent=None):
            if role == "search" and g.get("study"):
                cfg = {**cfg, **g["final"], "seed": g["seeds"]["search"][0]}
                cfg.pop("extend_to", None)
            result = one(idx, cfg, source, role, parent)
            if result["flagged"] and cfg["n"] < 256:
                fine = dict(cfg, n=min(256, max(96, cfg["n"] * 2)))
                try:
                    retry = one(1000 + idx, fine, "refine", "refine", result["id"])
                    self.db.log(
                        self.j,
                        "refinement",
                        dict(
                            original=result["id"],
                            refined=retry["id"],
                            flagged=retry["flagged"],
                        ),
                    )
                except (ValueError, ArithmeticError) as exc:
                    self.db.log(
                        self.j,
                        "refinement_failed",
                        dict(original=result["id"], error=str(exc)),
                    )
            return result

        if name == "solve_pde":
            return budget(brief(checked(0, p, "LLM")))
        if name in ("review_candidate", "compare_candidates", "test_robustness"):
            check(m["role"] == "search", "仅可使用搜索阶段的原始实验编号")
            check(
                m["job"] == self.j or eid == self.c["baseline"],
                "仅能复核本轮搜索或继承候选",
            )
            if self.c["task"] == "robust" and self.c["baseline"]:
                check(eid == self.c["baseline"], "复验必须沿用本轮锁定的候选")
            if name == "test_robustness" and g.get("study"):
                check(p["count"] == 5 and p["review"], "本协议锁定 count=5,review=true")
                check(
                    not any(
                        r["data"].get("role") == "holdout" and r["job"] != self.j
                        for r in history
                    ),
                    "研究会话留出已使用",
                )
            if name == "test_robustness":
                if self.c["task"] == "robust":
                    check(
                        p["count"] >= self.c["replicas"],
                        f"本任务至少需要 {self.c['replicas']} 个种子",
                    )
                if not locks:
                    self.db.log(
                        self.j,
                        "holdout_lock",
                        dict(candidate=eid, call=call, count=p["count"]),
                    )
            targets = [m]
            if name == "compare_candidates":
                check(self.c["baseline"], "尚无基线")
                baseline = verify(self.db, self.sid, self.c["baseline"], goal=g["id"])
                check(params(m) != params(baseline), "需不同候选")
                targets.append(baseline)
            out = []
            for i, target in enumerate(targets):
                cfg = {**dict(zip(P, params(target))), **g["final"]}
                plan = []
                if p.get("review", True):
                    vs = g["seeds"]["validation"]
                    plan = [("validation", s, {}) for s in vs]
                    if not i:
                        plan.extend(
                            [
                                ("grid", vs[0], dict(n=min(256, cfg["n"] * 3 // 2))),
                                ("time", vs[0], dict(dt=cfg["dt"] / 2)),
                            ]
                        )
                if name == "test_robustness":
                    count = p["count"]
                    first = self.c["holdout_start"]
                    prior_seeds = [
                        r["data"]["config"]["seed"]
                        for r in history
                        if r["job"] == self.j
                        and r["data"]["role"] == "holdout"
                        and r["call_id"] != call
                    ]
                    check(
                        not prior_seeds,
                        "本任务留出集已使用，不得根据留出结果调参或重选",
                    )
                    plan.extend(("holdout", first + k, {}) for k in range(count))
                runs = []
                errors = []
                for k, (role, seed, over) in enumerate(plan):
                    try:
                        r = checked(
                            100 * i + k,
                            {**cfg, "seed": seed, **over},
                            role,
                            role,
                            target["id"],
                        )
                    except (ValueError, ArithmeticError) as exc:
                        errors.append(dict(role=role, seed=seed, error=str(exc)))
                        continue
                    runs.append(r)
                out.append(
                    dict(
                        candidate=target["id"],
                        runs=[brief(r) for r in runs],
                        failures=errors,
                        review=review(runs, g, target),
                    )
                )
            return dict(results=out)
        method, bounds, k, prior = [
            p.pop(key) for key in ("method", "bounds", "trials", "prior")
        ]
        if (
            np.shape(bounds) != (3, 2)
            or np.min(bounds) <= 0
            or np.any(np.array(bounds)[:, 1] > [3, 3, 200])
        ):
            raise ValueError("检查 bounds，a,b≤3 且 d≤200")
        if g.get("study"):
            check(
                all(lo <= a < b <= h for (a, b), (lo, h) in zip(bounds, g["bounds"])),
                "搜索区间超出冻结范围",
            )
        runs, past = [], []
        for i in range(k):
            try:
                theta = suggest(
                    method,
                    bounds,
                    k,
                    p["seed"] + (0 if method == "grid" else i),
                    past,
                    prior,
                    g["targets"].get("wavelength"),
                )
                r = checked(i, dict(**p, **dict(zip(P, theta))), method)
            except (ValueError, FloatingPointError) as exc:
                if runs:
                    return budget(dict(runs=runs, interrupted=str(exc)))
                raise
            past.append((theta, r["score"]["loss"]))
            runs.append(brief(r))
        return budget(
            dict(runs=runs, exploratory_min=min(runs, key=lambda r: r["loss"])["id"])
        )
