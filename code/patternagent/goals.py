"""Deterministic minimum requirements. The model proposes experiments, never the scoring rules."""

import hashlib
import json
import re
from copy import deepcopy
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .features import DEFAULTS, features, read_target

PARAMS = ("a", "b", "d")
VERSION = "feature-1.0"
NORMAL = "截断绝对差/相对差，谱用总变差距离，加权均值"


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    ).hexdigest()


class Criteria(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    study: Literal["map", "inverse"] | None = None
    reason: str = Field(min_length=1, max_length=500)
    kind: Literal["spots", "stripes", "maze"] = "spots"
    targets: dict[str, float] = {}
    weights: dict[str, float] = {}
    n: int = Field(96, ge=48, le=192)
    T: float = Field(300, gt=0, le=1000)
    dt: float = Field(0.05, gt=0, le=0.1)
    eps: float = Field(0.01, gt=0, le=0.05)
    beta: float = Field(0.5, ge=0, le=10)
    loss_limit: float | None = Field(None, ge=0, le=1)
    steady_tol: float = Field(1e-5, gt=0, le=1e-5)
    polarity: Literal["auto", "dark", "bright"] = "auto"


def number(text, unit, default):
    match = re.search(
        r"(\d+|[一二两三四五六七八九十])\s*(?:个|组|次)?\s*(?:未参与搜索的|全新|新的?|不同的?|独立的?|随机|方程|初始|扰动|验证|测试|全新的|随机初始条件的){0,7}(?:"
        + unit
        + ")",
        text,
    )
    if not match:
        return default
    v = match[1]
    return (
        int(v)
        if v.isdigit()
        else ("一二三四五六七八九十".index(v.replace("两", "二")) + 1)
    )


def intent(q, img=False):
    def match(s):
        return re.search(s, q, re.I)

    if match(
        "回顾|查阅|查询|审查|审计|检查.{0,16}(历史|之前|结论|证据)|哪些结论|已有实验|总结之前|review|history"
    ) and not match(
        "重新求解|新增实验|补做|继续开展|再跑|进行模拟|数值模拟|继续优化|重新验证|开展新实验|再做|再进行"
    ):
        return "history"
    if match("鲁棒|稳健|换.{0,8}初|更换.{0,6}种子|复验|种子.{0,10}验证|holdout|robust"):
        return "robust"
    if match("优于|超过当前|改进当前|超越|比.{0,5}更好|outperform"):
        return "improve"
    if match(
        "寻找|搜索|优化|反求|逆向|设计参数|找到|生成.{0,20}(图案|条纹|斑)|search|optimi"
    ):
        return "search"
    if match(
        "模拟|数值实验|开展.{0,4}实验|做.{0,6}实验|进行.{0,6}实验|跑.{0,6}实验|研究.{0,15}影响|比较.{0,16}实测|重算|复算|继续实验|求解|运行实验|做实验|再跑|仿真|数值验证|生成|experiment|simulate"
    ):
        return "simulate"
    if match("图灵|稳定性|失稳|方程|波长|雅可比|平衡态|Jacobi|色散|Turing"):
        return "theory"
    if img:
        return "image"
    return "chat"


def make_contract(db, sid, q, image, new_image, opts):
    prev = db.rows("select id,opts,state from jobs where sid=? order by created", sid)
    contracts = [r["opts"]["contract"] for r in prev if "contract" in r["opts"]]
    old = contracts[-1]["goal"] if contracts else None
    task = intent(q, bool(new_image))
    candidates = db.rows(
        "select job,data from events where kind='verified' and job in (select id from jobs where sid=?) order by id",
        sid,
    )
    base = next(
        (
            e["data"]["focus"]
            for e in reversed(candidates)
            if old and e["data"].get("focus") and e["data"]["goal"] == old["id"]
        ),
        None,
    )
    kind = next(
        (
            k
            for k, p in [
                ("maze", "迷宫"),
                ("stripes", "条纹|斑马"),
                ("spots", "圆斑|斑点|圆形斑"),
            ]
            if re.search(p, q)
        ),
        None,
    )
    count = re.search(r"(\d+)\s*(?:个|枚)\s*[^。！？\n]{0,18}?(?:斑点|圆斑|亮斑)", q)
    if re.search("不指定|没有指定|不.{0,5}固定|不限数量|不要求数量|无需指定", q):
        count = None
    explicit = opts.get("criteria")
    props = Criteria.model_validate(
        explicit
        or dict(reason="初始研究配置", kind=kind or (old or {}).get("kind", "spots"))
    )
    first_research = bool(
        old
        and task in ("simulate", "search")
        and not any(x["new_data"] or x["goal"]["image"] for x in contracts)
    )
    new_design = bool(
        old
        and not old["image"]
        and old["reason"] in ("首次创建", "首次定义数值任务")
        and kind
        and task == "search"
        and not any(
            x["task"] == "search" and x["goal"]["id"] == old["id"] for x in contracts
        )
    )
    changed = bool(
        first_research
        or new_design
        or new_image
        or explicit
        or (kind and old and kind != old["kind"])
        or (count and old and old["targets"].get("count") != float(count[1]))
        or (
            old
            and "count" in old["targets"]
            and re.search("不指定|没有指定|不限数量|不要求数量|不.{0,5}固定", q)
        )
    )
    if (
        task in ("history", "robust", "theory", "chat")
        and not explicit
        and not new_image
    ):
        changed = False
    if opts.get("lock_image") and (explicit or count):
        raise ValueError("锁定图片时不能附加手动目标或权重")
    if old and not changed:
        goal = deepcopy(old)
    else:
        defaults, weights = DEFAULTS[props.kind]
        target = (
            features(read_target(db.root / image), True, props.polarity)
            if image
            else None
        )
        if target and target["flat"]:
            raise ValueError("目标图缺少对比度")
        user = dict(props.targets)
        if count:
            user["count"] = int(count[1])
        if any(
            k
            not in {
                "area",
                "fraction",
                "nn",
                "count",
                "components",
                "area_cv",
                "nn_cv",
                "circularity",
                "direction",
                "wavelength",
                "wavenumber",
            }
            or v < 0
            for k, v in user.items()
        ):
            raise ValueError("目标特征不合法")
        desired = {
            **(
                {k: target[k] for k in weights if target.get(k) is not None}
                if target
                else defaults
            ),
            **user,
        }
        w = {k: props.weights.get(k, weights.get(k, 2)) for k in desired}
        if min(w.values()) < 0 or sum(w.values()) <= 0 or set(props.weights) - set(w):
            raise ValueError("权重不合法")
        if (
            abs(props.T / props.dt - round(props.T / props.dt)) > 1e-8
            or props.T / props.dt > 50000
        ):
            raise ValueError("复核步长与终点不兼容")
        goal = dict(
            version=old["version"] + 1 if old else 1,
            parent=old["id"] if old else None,
            original=q,
            reason=props.reason
            if explicit
            else (
                "首次定义数值任务"
                if first_research
                else "首次指定逆设计问题"
                if new_design
                else "用户变更图像、类别或数量目标"
                if old
                else "首次创建"
            ),
            kind=props.kind,
            targets=desired,
            weights=w,
            user_targets=user,
            image=image,
            polarity=props.polarity,
            normalization=NORMAL,
            metric=VERSION,
            bounds=[[0, 3], [0, 3], [0, 200]],
            final=dict(n=props.n, T=props.T, dt=props.dt, eps=props.eps),
            sensitivity=0.05,
            beta=props.beta,
            loss_limit=props.loss_limit,
            steady_tol=props.steady_tol,
            steady_window=5,
            seeds={
                "search": [0, 999999],
                "validation": [1000001, 1000002, 1000003],
                "holdout": [2000000, 2147483646],
            },
        )
        if props.study:
            from .spot_protocol import measure, protocol

            if props.weights or set(user) - {"count"} or props.kind != "spots":
                raise ValueError("预实验固定为亮斑评价")
            target = measure(read_target(db.root / image), True) if image else None
            goal.update(protocol(props.study, target, user.get("count")))
        goal["id"] = digest(goal)[:16]
        base = None
    nums = {
        k: float(v)
        for k, v in re.findall(r"(?<![a-zA-Z])([abd])\s*[=＝]\s*(\d*\.?\d+)", q)
    }
    if task == "chat" and nums:
        task = "theory"
    trials = number(q, "种子|初值|初始条件", 3)
    distinct = number(q, "参数", 1)

    if task not in ("simulate", "search"):
        distinct = 1
    want = bool(re.search("猜想|假设|conjecture", q, re.I))
    if old and old.get("study") and not explicit and not new_image:
        if changed:
            raise ValueError("固定预实验需另开会话变更目标")
    return dict(
        needs_band=bool(re.search("图灵|色散|失稳|波长|Turing", q)),
        holdout_start=goal["seeds"]["holdout"][0]
        if goal.get("study")
        else 2000000 + 100 * len(prev),
        task=task,
        question=q,
        goal=goal,
        minimum=distinct,
        replicas=trials,
        baseline=base,
        parameters=nums,
        hypothesis=want,
        new_data=task in ("simulate", "search", "robust", "improve"),
        requires_history=task == "history"
        or bool(re.search("回顾|查阅|查询|审查|审计", q)),
        requires_theory=task == "theory"
        or (goal.get("study") == "map" and "理论" in q)
        or bool(re.search("理论.{0,12}(预测|波长|计算|比较)|图灵判别", q)),
        compare=bool(re.search("比较|对比|compare", q, re.I)),
        stable_required=bool(re.search("稳定.{0,6}(斑点|斑图|条纹)|达到稳态", q)),
        seeds_policy="search <1000000; validation 固定配对; holdout 各任务不重复",
    )


def evaluate(f, g):
    from .features import score

    # Explicit targets are frozen, including any spectrum extracted from the original image.
    if f["flat"] or (g.get("study") and f["count"] < 2):
        return dict(loss=1.0, similarity=0.0, terms={}, reason="低对比度")
    return score(f, g["kind"], goal=g["targets"], weights=g["weights"], frozen=True)


def theta(m):
    return tuple(m["config"][k] for k in PARAMS)


def extract(field, g, image=False):
    from .spot_protocol import VERSION as spot_version
    from .spot_protocol import measure

    if g["metric"] == spot_version:
        return measure(field, image)
    if g["metric"] != VERSION:
        raise ValueError("未知评价版本")
    return features(field, image, g["polarity"] if image else "auto")
