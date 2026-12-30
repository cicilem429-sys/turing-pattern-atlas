import fcntl
import json
import re
import threading
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .evidence import memory
from .features import read_target
from .goals import Criteria, make_contract
from .media import dump
from .provider import APIError, DeepSeek, settings
from .report import report
from .storage import BudgetError, Store, uid
from .tools import TOOLS, Toolkit
from .verdict import audited, conclude, table

PROMPT = """你是 PatternAgent，中文数学研究智能体。Schnakenberg 模型 u_t=Δu+a-u+u²v, v_t=dΔv+b-u²v，边长40，零通量。自主理解任务、制定方案、决定调用哪些工具、参数、算法与探索边界，分析实际反馈，调整策略或停止。每次工具 reason 用一句话给出可公开的研究假设、依据或对上次失败的分析，不要输出私有思维链。可以在工具调用时用 content 简述公开计划。少量分批实验即可，避免无意义重复。
任务合同给出最低要求。必须实际完成 new_data，需回顾时查询历史。搜索可用 solve_pde 或 run_parameter_search，评价目标固定，勿传 goal,kind,weights；低损失较好，低对比度 flat 无效，flagged 离散异常不可推荐。探索 seed 小于一百万。可用 extend_to 延长，近稳态需通过残差。自主选候选。若需推荐可用 test_robustness(experiment_id=搜索ID,count=留出数,review=true) 自动做网格步长与独立验证，仅在完成全部探索后做一次留出，开启后锁定该候选，禁止再搜索或比较。robust 任务必须复验 baseline（已有时），count 至少 replicas。improve 需用 compare_candidates 指定新搜索ID，与合同 baseline 同条件比较。配对仅按验证集风险。若暂时无法复核，可如实停止。严禁依据留出成绩调参。数值规律不能冒充证明。
结束时只返回一个 JSON 对象，不用代码块、公式或自然语言。系统会从真实数据库渲染正式结论和解释。可用 intent 表明理解的任务类型，选 chat、theory、image、simulate、search、robust、history、improve；不能降级或取消合同要求。普通对话可用 topic 选 tools、model、methods、limits、validation。勿发 reply 等自由文本。若合同要求 requires_history 或 requires_theory，必须提供对应工具证据。search、improve 和希望保留候选时必须提供 candidate 为本轮原始搜索ID；robust 用 baseline。basis 从 uniformity,circularity,dispersion,loss,sensitivity,coverage,residual 选一个作为分析角度。若要求猜想，提供 hypothesis 对象，variable 选 a,b,d,seed,T,n，metric 选 count,area,area_cv,circularity,nn_cv,loss,wavelength,residual，trend 选 increase,decrease,sensitive,nonmonotone。禁止编造实验、表格和路径。"""


def without_prior(x):
    if isinstance(x, dict):
        return {
            k: without_prior(v)
            for k, v in x.items()
            if k not in ("turing", "dominant", "linear")
        }
    if isinstance(x, list):
        return [without_prior(v) for v in x]
    return x


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    model: Literal["deepseek-flash", "deepseek-v4-pro"] = Field(
        default_factory=lambda: settings()["model"]
    )
    calls: int = Field(0, ge=0)
    tokens: int = Field(0, ge=0)
    cny: float = Field(100, gt=0, le=100)
    pdes: int = Field(0, ge=0)
    criteria: Criteria | None = None
    lock_image: bool = False
    variant: Literal["math", "plain"] = "math"


class Halt(Exception):
    pass


class Agent:
    def __init__(self, root=None, provider=None):
        self.db = Store(root) if root else Store()
        self.provider = provider or DeepSeek()

    def create_session(self, title="新研究"):
        return self.db.new(title)

    def upload(self, path):
        filename = uid() + ".png"
        read_target(path).save(self.db.root / filename)
        return filename

    def send(
        self, message, session_id=None, image=None, options=None, background=False
    ):
        if not message.strip() or len(message) > 12000:
            raise ValueError("请输入 1–12000 个字符")
        opts = Options.model_validate(options or {}).model_dump()
        sid = session_id or self.create_session(message[:24])
        previous = self.db.rows(
            "SELECT image FROM jobs WHERE sid=? ORDER BY created", sid
        )
        new_image = image is not None
        image = (
            self.upload(image)
            if image
            else (previous[-1]["image"] if previous else None)
        )
        extra = (
            "数学先验：s=a+b，q=(b-a)/s，经典图灵需0<q<s² 且 d*q-s²>2*s*sqrt(d)，故 b>a。可用 prior=true 批量搜索。避免反复手工猜测无效区域。"
            if opts["variant"] == "math"
            else "直接利用实验反馈搜索，禁用理论过滤。"
        )
        extra += "当前可用目标图。" if image else "没有图片，必须设 use_image=false。"
        if opts["lock_image"]:
            if not image:
                raise ValueError("锁定目标需先上传图片")
            extra += "本轮仅用图片原始特征评分，不传目标和权重。"
        c = make_contract(self.db, sid, message, image, new_image, opts)
        if c["goal"].get("study"):
            from .spot_protocol import instruction

            extra += instruction(c["goal"], c["task"])
        opts["contract"] = c
        h = memory(self.db, sid, c["goal"], 4)
        if (
            c["task"] == "robust"
            and re.search("最佳|最优|最低风险|best", message, re.I)
            and h["best_paired"]
        ):
            c["baseline"] = h["best_paired"]["candidate"]
            c["selection"] = "固定验证集最低风险，排除异常，未使用留出集排名"
        if c["task"] in ("simulate", "improve", "search"):
            for rec in h["history"]:
                rec.get("review", {}).pop("holdout", None)
        context = dict(contract=c, structured_history=h)
        if opts["variant"] == "plain":
            context = without_prior(context)
        msgs = [
            dict(
                role="system",
                content=PROMPT
                + extra
                + "\n任务合同与结构化记忆（假设未验证）"
                + dump(context),
            )
        ]
        msgs.append(
            dict(
                role="user",
                content=message
                + ("（本会话有目标图，可调用分析工具）" if image else ""),
            )
        )
        j = self.db.start(sid, message, image, opts, msgs)
        return self.launch(j, background)

    def chat(self, message, **kwargs):
        r = self.send(message, **kwargs)
        if r["state"] == "error":
            raise RuntimeError(r["error"])
        return r["answer"]

    def launch(self, j, background):
        if background:
            threading.Thread(target=self._run, args=(j,), daemon=False).start()
        else:
            self._run(j)
        return self.db.job(j)

    def control(self, j, action, background=True):
        db = self.db
        state = db.job(j)["state"]
        if action == "resume":
            if "contract" not in db.job(j)["opts"]:
                raise ValueError("旧版任务不能继续，请创建新版任务")
            db.transition(j, ("paused", "error"), "running")
            db.log(j, "control", dict(action="resume"))
            return self.launch(j, background)
        if action == "pause":
            db.transition(j, ("running",), "pausing")
        elif action == "stop":
            if state in ("paused", "error"):
                db.transition(j, (state,), "stopped")
            else:
                db.transition(j, ("running", "pausing"), "stopping")
        else:
            raise ValueError("未知操作")
        db.log(j, "control", dict(action=action))
        if db.job(j)["state"] == "stopped":
            report(db, j)
        return db.job(j)

    def recover(self):
        for row in self.db.rows(
            "SELECT id,state FROM jobs WHERE state IN ('running','pausing','stopping')"
        ):
            j = row["id"]
            with (self.db.root / (j + ".lock")).open("a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                self.db.update(
                    j,
                    state="stopped" if row["state"] == "stopping" else "paused",
                    progress="进程已中断",
                )

    def _run(self, j):
        db = self.db
        with (db.root / (j + ".lock")).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                self.loop(db.job(j))
            except Halt:
                db.update(
                    j, state="paused" if db.job(j)["state"] == "pausing" else "stopped"
                )
            except Exception as e:
                msg = (
                    str(e)
                    if isinstance(e, (APIError, BudgetError, ValueError))
                    else type(e).__name__
                )
                db.log(j, "error", dict(message=msg))
                db.update(
                    j,
                    state="error",
                    error=msg,
                    answer="任务失败，未形成可采信结论。" + msg,
                )
            finally:
                db.update(j, progress="")
                report(db, j)

    def loop(self, job, *, panel=None):
        db, j, msgs, opts = self.db, job["id"], job["messages"], job["opts"]

        def check():
            if db.rows("SELECT state FROM jobs WHERE id=?", j)[0]["state"] != "running":
                raise Halt()

        tools = panel if panel is not None else Toolkit(db, job, check)
        registry = panel.registry if panel is not None else TOOLS
        judge = panel.judge if panel is not None else conclude
        allowed = {
            k: t
            for k, (_, t) in registry.items()
            if opts["variant"] == "math"
            or k
            not in {
                "compute_equilibrium",
                "compute_jacobian",
                "check_turing_conditions",
                "predict_wavelength",
                "compute_dispersion_relation",
            }
        }
        if tools.g.get("study"):
            excluded = {"test_robustness", "review_candidate", "compare_candidates"}
            if tools.c["task"] == "robust":
                excluded = {
                    "solve_pde",
                    "run_parameter_search",
                    "review_candidate",
                    "compare_candidates",
                }
            allowed = {k: v for k, v in allowed.items() if k not in excluded}
        errors = 0
        recent = []
        while True:
            check()
            last = (
                None
                if msgs[-1]["role"] == "user"
                else next((m for m in reversed(msgs) if m["role"] == "assistant"), None)
            )
            if last and not last.get("tool_calls"):
                db.update(j, progress="模型已回答，正在核验")
                try:
                    state, answer, record = judge(
                        db, job, last.get("content"), allowed
                    )
                except (ValueError, OSError, KeyError) as exc:
                    why = (
                        str(exc)[:400]
                        if isinstance(exc, ValueError)
                        else "计算文件或登记字段缺失"
                    )
                    db.log(j, "verification_rejected", dict(error=why))
                    if (
                        len(
                            db.rows(
                                "select id from events where job=? and kind='verification_rejected'",
                                j,
                            )
                        )
                        >= 3
                    ):
                        try:
                            rows = [] if panel is not None else audited(db, job)
                        except (ValueError, OSError, KeyError):
                            rows = []
                        db.update(
                            j,
                            state="partial" if rows else "insufficient",
                            answer="任务未完成，证据不足。"
                            + (
                                "请查看核验记录。"
                                if any(k in why for k in ("字段", "引用"))
                                else why
                            )
                            + (
                                "\n\n以下仅为已核对的单次计算，不支持正式结论。\n"
                                + table(rows)
                                if rows
                                else ""
                            ),
                        )
                        return
                    msgs.append(
                        dict(
                            role="user",
                            content="程序核验未通过。"
                            + why
                            + "。请自主补充实验或修正 JSON 结论，不得杜撰证据。",
                        )
                    )
                    db.update(j, messages=dump(msgs))
                    continue
                check()
                db.log(j, "verified", record)
                db.update(j, state=state, answer=answer)
                return
            responded = set()
            for m in reversed(msgs):
                if m["role"] != "tool":
                    break
                responded.add(m["tool_call_id"])
            pending = [
                c
                for c in (last or {}).get("tool_calls", [])
                if c["id"] not in responded
            ]
            if pending:
                for c in pending:
                    check()
                    f = c["function"]
                    name = f["name"]
                    db.update(j, progress=name)
                    try:
                        args = json.loads(f["arguments"])
                        if name not in allowed or not isinstance(args, dict):
                            raise ValueError("工具或参数格式错误")
                        if opts["variant"] == "plain" and args.get("prior"):
                            raise ValueError("当前组禁用先验")
                        signature = dump(
                            [name, {k: v for k, v in args.items() if k != "reason"}]
                        )
                        recent.append(signature)
                        if recent[-8:].count(signature) > 3:
                            raise APIError("重复相同工具调用，已中断")
                        result = tools.run(name, args, c["id"])
                        if opts["variant"] == "plain":
                            result = without_prior(result)
                        errors = 0
                    except (ValueError, ArithmeticError, ValidationError) as e:
                        result = {"error": str(e)[:600]}
                        errors += 1
                    db.log(j, "feedback", dict(call=c["id"], tool=name, result=result))
                    msgs.append(
                        dict(role="tool", tool_call_id=c["id"], content=dump(result))
                    )
                    db.update(j, messages=dump(msgs))
                    if errors >= 4:
                        raise APIError("连续四次工具失败，暂停检查")
                continue
            if len(dump(msgs).encode()) > 1500000:
                raise APIError("会话过长，请分段研究")
            payload = dict(
                model=opts["model"],
                messages=msgs,
                tools=list(allowed.values()),
                thinking={"type": "disabled"},
                max_tokens=4096,
                stream=False,
            )
            for retry in range(3):
                check()
                if isinstance(self.provider, DeepSeek) and not settings()["configured"]:
                    raise APIError("请在本地配置 API Key")
                rid = db.reserve(j, payload, opts)
                db.update(j, progress="等待模型决策")
                db.log(
                    j,
                    "request",
                    dict(
                        request=rid,
                        model=opts["model"],
                        messages=len(msgs),
                        max_tokens=payload["max_tokens"],
                        tools=list(allowed),
                    ),
                )
                try:
                    reply = self.provider.request(payload)
                    break
                except APIError as e:
                    db.log(j, "api_error", dict(request=rid, message=str(e)))
                    if not e.retry or retry == 2:
                        raise
                    time.sleep(2**retry)
            u = reply["usage"]
            db.settle(rid, opts["model"], u)
            choice = reply["choices"][0]
            message = {
                k: v
                for k, v in choice["message"].items()
                if k in ("role", "content", "tool_calls")
            }
            db.log(
                j,
                "response",
                dict(
                    request=rid,
                    id=reply.get("id"),
                    model=reply.get("model"),
                    usage=u,
                    finish=choice["finish_reason"],
                    message=message,
                ),
            )
            if choice["finish_reason"] not in ("tool_calls", "stop"):
                raise APIError("模型输出未完成 " + choice["finish_reason"])
            msgs.append(message)
            db.update(j, messages=dump(msgs))
