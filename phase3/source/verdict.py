"""Public result grammar. Model text and reasons remain in audit, outside the fact channel."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .evidence import check, memory, review, stats, verify
from .formulas import check_theory_call, theory_text
from .goals import theta


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Hypothesis(Strict):
    variable: Literal["a", "b", "d", "seed", "T", "n"]
    metric: Literal[
        "count",
        "area",
        "area_cv",
        "circularity",
        "nn_cv",
        "loss",
        "wavelength",
        "residual",
    ]
    trend: Literal["increase", "decrease", "sensitive", "nonmonotone"]


class Conclusion(Strict):
    intent: (
        Literal[
            "chat",
            "theory",
            "image",
            "simulate",
            "search",
            "robust",
            "improve",
            "history",
        ]
        | None
    ) = None
    topic: Literal["tools", "model", "methods", "limits", "validation"] = "tools"
    candidate: str | None = Field(None, pattern="^[0-9a-f]{16}$")
    basis: Literal[
        "uniformity",
        "circularity",
        "dispersion",
        "loss",
        "sensitivity",
        "coverage",
        "residual",
    ] = "coverage"
    hypothesis: Hypothesis | None = None
    references: list[dict] = Field(default_factory=list, max_length=50)


def decode(raw):
    raw = (raw or "").strip()
    if raw.startswith("\x60\x60\x60json") and raw.endswith("\x60\x60\x60"):
        raw = raw[7:-3]
    try:
        return Conclusion.model_validate_json(raw)
    except ValidationError as exc:
        raise ValueError(
            "仅允许规定的 JSON 字段，公式、自由结论、数值表和路径由程序生成。无候选时用 {}。错误字段 "
            + str(exc.errors()[0]["loc"])
        ) from None


def audited(db, job):
    return [
        verify(
            db, job["sid"], r["id"], job["id"], job["opts"]["contract"]["goal"]["id"]
        )
        for r in db.rows(
            "select id from experiments where job=? order by ts", job["id"]
        )
    ]


def table(ms):
    if not ms:
        return ""
    lines = [
        "|实验 ID|用途|a, b, d|种子|网格|dt|T|亮斑|圆度|面积 CV|间距 CV|损失|残差|状态|",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for m in ms:
        c = m["config"]
        f = m["features"]

        def fmt(k):
            return "—" if f.get(k) is None else f"{f[k]:.4f}"

        lines.append(
            f"|{m['id']}|{m['role']}|{', '.join(str(x) for x in theta(m))}|{c['seed']}|{c['n']}|{c['dt']}|{c['T']}|{f['count']}|{fmt('circularity')}|{fmt('area_cv')}|{fmt('nn_cv')}|{m['score']['loss']:.6f}|{m['residual']:.3g}|{m['stage']}{'·离散异常' if m['flagged'] else ''}{'·低对比度' if f['flat'] else ''}|"
        )
    return "\n".join(lines)


def history_text(h):
    lines = [
        f"当前目标有 {h['total']} 次已核对计算，其中 {h['flagged']} 次有离散异常，{h['not_steady']} 次未达到近稳态。这些场不能据此断言长期稳定。"
    ]
    for rec in h["history"]:
        hyp = rec.get("interpretation", {}).get("hypothesis")
        if hyp:
            lines.append("此前未验证猜想 " + str(hyp))
        lines.append(
            f"任务 {rec['job']} · {rec['task']} · 目标 {rec['goal']} · 新增 {rec['n']} 次。"
            + rec["scope"]
        )
    if h["pending"]:
        lines.append("未采信任务（含旧版记录）" + str(h["pending"]))
    if h["failures"]:
        lines.append(f"查询窗口内有 {len(h['failures'])} 条失败日志。")
    if h["best_paired"]:
        b = h["best_paired"]
        lines.append(
            f"相同验证集内最低已复算风险 {b['risk']:.6f}，参数 {b['parameters']}。该比较未替代网格、时间和独立留出复核。"
        )
    lines.append("历史假设仅供检验。有限样本不能证明普适规律、全局最优或收敛。")
    return "\n".join(lines)


def conclude(db, job, raw, allowed):
    c = job["opts"]["contract"]
    g = c["goal"]
    task = c["task"]
    sid = job["sid"]
    j = job["id"]
    events = db.events(j)
    successful = {
        e["data"]["call"]: e["data"]
        for e in events
        if e["kind"] == "feedback"
        and not (
            isinstance(e["data"]["result"], dict) and "error" in e["data"]["result"]
        )
    }
    calls = [
        e["data"]
        for e in events
        if e["kind"] == "decision" and e["data"]["call"] in successful
    ]
    names = {x["tool"] for x in calls}
    for x in calls:
        check_theory_call(x["tool"], x["args"], successful[x["call"]]["result"])
    ms = audited(db, job)
    if c["new_data"]:
        check(ms, "本任务未成功登记新实验，必须实际执行求解")
    output = decode(raw)
    if output.intent and output.intent != task:
        check(
            task == "chat"
            or (task == "simulate" and output.intent in ("search", "improve")),
            "模型意图不能降低原任务的最低要求，请省略 intent 或与合同一致",
        )
        task = output.intent
    for ref in output.references:
        verify(
            db,
            sid,
            ref.get("id", "") if isinstance(ref.get("id"), str) else "",
            j,
            g["id"],
            ref,
        )
    lines = []
    focus = None
    recommended = False
    info = {}
    scope = "未做数值推断。"
    base = c["baseline"]
    if c["hypothesis"]:
        check(output.hypothesis, "需提出结构化可检验猜想")
    if task == "history" or c["requires_history"]:
        check("query_experiment_history" in names, "请先查询结构化历史")
        lines.append(history_text(memory(db, sid, g, 100, exclude=j)))
    if task == "image":
        check("analyze_target_image" in names, "需实际分析目标图片")
        lines.append(
            "目标图特征 "
            + json.dumps(
                next(
                    x["result"]
                    for x in successful.values()
                    if x["tool"] == "analyze_target_image"
                ),
                ensure_ascii=False,
            )
        )
    if task == "theory" or c.get("requires_theory"):
        ts = [
            x
            for x in calls
            if x["tool"]
            in (
                "check_turing_conditions",
                "predict_wavelength",
                "compute_dispersion_relation",
            )
            and all(x["args"].get(k) == v for k, v in c["parameters"].items())
        ]
        if not ts:
            simple = [
                x
                for x in calls
                if x["tool"] in ("compute_equilibrium", "compute_jacobian")
                and all(x["args"].get(k) == v for k, v in c["parameters"].items())
            ]
            check(
                simple and not c["needs_band"],
                "需要匹配用户参数的理论工具，请调用 check_turing_conditions",
            )
            for x in simple:
                lines.append(x["tool"] + " " + str(successful[x["call"]]["result"]))
        seen = set()
        for x in ts:
            p = tuple(x["args"][k] for k in ("a", "b", "d"))
            if p not in seen:
                lines.append(theory_text(*p))
                seen.add(p)
            if x["tool"] == "compute_dispersion_relation":
                lines.append(str(successful[x["call"]]["result"]))
        scope = "仅线性理论，不推出非线性终场。"
    if task == "chat" and output.topic != "tools":
        lines.append(
            dict(
                model=r"研究 Schnakenberg 模型，\(u_t=\Delta u+a-u+u^2v,\ v_t=d\Delta v+b-u^2v\)。在正方形上采用零通量边界，从均匀平衡附近的随机扰动出发。",
                methods="用单元中心差分和半隐式 SBDF2 求解。可先检验线性失稳带，再用随机、网格、局部或贝叶斯搜索。正式比较要求相同的目标和离散条件。",
                limits="线性失稳只控制微小扰动。有限时间形态、离散误差和少数初值都限制结论的适用范围。",
                validation="验证种子用于同条件配对，独立留出用于估计风险。近稳态还要求变化率和方程残差都足够小。",
            )[output.topic]
        )
    elif task == "chat" and not ms:
        lines.append(
            "你好，我是 PatternAgent，研究 Schnakenberg 反应扩散方程。我可以分析平衡态与图灵失稳、设计数值实验、比较图案并复核不同初值下的结果。\n本轮可调用的工具有 "
            + "、".join(allowed)
            + "。"
        )
    if task in ("simulate", "search", "improve"):
        search = [
            m
            for m in ms
            if m["role"] == "search"
            and all(m["config"][k] == v for k, v in c["parameters"].items())
        ]
        check(
            len({theta(m) for m in search}) >= c["minimum"],
            f"至少需要 {c['minimum']} 组匹配的不同参数实验",
        )
        if c.get("compare") and len(search) > 1:
            groups = {}
            for m in search:
                key = tuple(m["config"][k] for k in ("n", "dt", "T", "seed", "eps"))
                if not m["flagged"]:
                    groups.setdefault(key, []).append(m)
            for key, group in groups.items():
                if len({theta(m) for m in group}) < 2:
                    continue
                lines.append(
                    f"同条件探索（网格、步长、终点、种子、振幅）{key}。亮斑数范围 {min(x['features']['count'] for x in group)} 到 {max(x['features']['count'] for x in group)}。仅作形态比较，不作正式排名。"
                )
        if not output.candidate and task == "simulate" and len(search) == 1:
            output.candidate = search[0]["id"]
        if task in ("search", "improve"):
            check(output.candidate, "需选定本轮搜索实验原始 ID")
    if task == "robust" and not base and not output.candidate:
        raise ValueError("未找到原候选，请指定当前搜索ID")
    if output.candidate:
        focus = verify(
            db, sid, output.candidate, None if task == "robust" else j, g["id"]
        )
        check(focus["role"] == "search", "候选必须是原始搜索实验 ID")
        check(
            all(focus["config"][k] == v for k, v in c["parameters"].items()),
            "候选不符合用户指定参数",
        )
    if task == "robust":
        if base:
            check(not focus or focus["id"] == base, "不能替换待验证候选")
            focus = verify(db, sid, base, goal=g["id"])
        check(focus, "没有已核验的候选，请先完成候选搜索")
        check(
            all(focus["config"][k] == v for k, v in c["parameters"].items()),
            "与指定参数不符",
        )
    locks = [e["data"] for e in events if e["kind"] == "holdout_lock"]
    if locks:
        lock = locks[0]
        check(
            focus and focus["id"] == lock["candidate"],
            "留出集已开启，必须沿用 " + lock["candidate"],
        )
        check(
            sum(m["role"] == "holdout" and m["parent"] == focus["id"] for m in ms)
            == lock["count"],
            "留出试验不完整，无法确认结论",
        )
    if c["stable_required"]:
        check(focus, "缺少可核验稳态的候选")
    if ms:
        lines.append(
            f"**数值结果**　目标 v{g['version']} · {g['id']}，{g['kind']}。指标权重 {g['weights']}。同表包含探索及复核记录，不跨条件排序。"
        )
        lines.append(table(ms))
        scope = f"仅限本次离散条件。有 {sum(m['flagged'] for m in ms)} 组离散异常，{sum(not m['steady'] for m in ms)} 组未达到近稳态。"
    failed = [e["data"] for e in events if e["kind"] == "failed_simulation"]
    if focus:
        info = review(ms, g, focus)
        if c.get("selection"):
            lines.append("选取依据为" + c["selection"] + "。")
        if info["paired"]:
            lines.append(
                f"统一验证集样本风险 {info['paired']['risk']:.6f}，验证种子 {g['seeds']['validation']}。"
            )
        basis = dict(
            uniformity="面积与间距离散程度",
            circularity="平均圆度",
            dispersion="线性模态与空间尺度",
            loss="综合损失",
            sensitivity="对扰动与离散设置的敏感性",
            coverage="候选区域覆盖",
            residual="终场残差",
        )[output.basis]
        lines.append(
            f"模型选择继续考察 {focus['id']}，参数 {theta(focus)}，关注{basis}。"
        )
        hs = [
            m
            for m in ms
            if m["role"] == "holdout"
            and theta(m) == theta(focus)
            and m["parent"] == focus["id"]
        ]
        if hs and task != "robust" and focus["job"] != j:
            raise ValueError("留出验证与候选不匹配")
        if task == "robust":
            check(
                len(hs) >= c["replicas"],
                f"需为候选 {focus['id']} 完成至少 {c['replicas']} 个本轮新留出种子，请调用 test_robustness",
            )
        if hs:
            check(
                all(
                    c["holdout_start"] <= m["config"]["seed"] < c["holdout_start"] + 100
                    for m in hs
                ),
                "留出种子不独立",
            )
            s = stats(hs, g, sum(x.get("role") == "holdout" for x in failed))
            info["holdout"] = s
            rate = (
                "未设损失达标线，不计算达成率"
                if s["success"] is None
                else f"达成率 {s['success']:.2%}"
            )
            lines.append(
                f"**独立留出**　成功 {s['n']} 次，失败 {s['failures']} 次。均值 {s['mean']:.6f}，总体标准差 {s['std']:.6f}，风险（均值 + {g['beta']} × 标准差）{s['risk']:.6f}。亮斑数对应频数 {s['counts']}，近稳态 {s['steady']}/{s['n']}。{rate}。仅描述本批样本，未计失败的损失。"
            )
            recommended = bool(
                info["passed"]
                and len(hs) >= 2
                and not (s["flagged"] or s["flat"] or failed)
                and (
                    (len(hs) == 5 and s["success"] >= 0.8)
                    if g.get("study")
                    else (s["success"] is None or s["success"] == 1)
                )
            )
        if "grid_delta" in info:
            lines.append(
                f"首个验证种子加密网格及减半步长的损失绝对变化分别为 {info['grid_delta']:.6g} 和 {info['time_delta']:.6g}。筛查阈值 {g['sensitivity']}，综合筛查{'通过' if info['passed'] else '未通过'}。这不是收敛证明。"
            )
        if c["stable_required"]:
            check(
                recommended
                and all(
                    m["steady"]
                    for m in ms
                    if theta(m) == theta(focus)
                    and m["role"] in ("validation", "grid", "time", "holdout")
                ),
                "未完成无异常的近稳态复核",
            )
        if task == "improve":
            check(base, "没有同版本历史基线")
            old = verify(db, sid, base, goal=g["id"])
            check(theta(old) != theta(focus), "需另选参数")
            a = review(ms, g, old)["paired"]
            b = info["paired"]
            check(
                a and b,
                "缺少同条件且无离散异常的配对数据，请调用 compare_candidates 或另选候选",
            )
            improves = b["risk"] < a["risk"] and info["passed"] and not b["flat"]
            info.update(baseline=a, improves=improves)
            lines.append(
                f"相同验证种子 {g['seeds']['validation']} 下，原风险 {a['risk']:.6f}，新风险 {b['risk']:.6f}。"
                + (
                    "找到样本风险更低的候选，仍须独立复验。"
                    if improves
                    else "未找到经复核更优的候选，保留原基线。"
                )
            )
            if not improves:
                focus = old
                recommended = False
        scope += (
            " 通过有限时间复核，可作该目标下的样本候选，不能推出长期稳定。"
            if recommended
            else " 仅为探索候选，缺少完整通过的网格、步长或留出复核，不作最终推荐。"
        )
    if failed:
        lines.append(f"本任务另有 {len(failed)} 次求解失败，详见审计。")
    if ms:
        lines.append(scope)
    if output.hypothesis:
        h = output.hypothesis
        trend = dict(
            increase="上升",
            decrease="下降",
            sensitive="敏感变化",
            nonmonotone="非单调变化",
        )[h.trend]
        lines.append(
            f"**模型提出的数学猜想（未验证）**　在当前研究区域控制其他条件，改变 {h.variable} 时，{h.metric} 是否表现出{trend}？需要新的受控实验。"
        )
    state = "done" if task == "chat" and not ms else "verified"
    return (
        state,
        "\n\n".join(lines),
        dict(
            goal=g["id"],
            task=task,
            n=len(ms),
            scope=scope,
            focus=focus and focus["id"],
            recommended=recommended,
            review=info,
            interpretation=output.model_dump(exclude={"references"}),
        ),
    )
