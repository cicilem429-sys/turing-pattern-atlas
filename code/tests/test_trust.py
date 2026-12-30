"""Regression tests using explicit protocol doubles, never real research results."""

import json
from pathlib import Path

import numpy as np
import pytest

from patternagent import Agent
from patternagent.evidence import verify
from patternagent.formulas import facts, theory_text
from patternagent.goals import make_contract
from patternagent.tools import Toolkit
from patternagent.verdict import conclude


class Replay:
    def __init__(self, content):
        self.content = content
        self.inputs = []

    def request(self, payload):
        self.inputs.append(json.dumps(payload, ensure_ascii=False))
        return dict(
            usage=dict(total_tokens=20, prompt_tokens=15, completion_tokens=5),
            choices=[
                dict(
                    message=dict(role="assistant", content=self.content),
                    finish_reason="stop",
                )
            ],
        )


def test_replay_v1_without_execution(tmp_path):
    case = json.loads((Path(__file__).parent / "fixtures/v1_false.json").read_text())
    p = Replay(case["answer"])
    a = Agent(tmp_path, p)
    j = a.send(case["question"])
    assert j["state"] == "insufficient"
    assert not a.db.experiments(j["sid"])
    assert "6a366e28e1a4497a" not in j["answer"]
    assert len(p.inputs) > 1 and "核验" in p.inputs[-1]
    assert any(
        e["kind"] == "response" and e["data"]["message"]["content"] == case["answer"]
        for e in a.db.events(j["id"])
    )


@pytest.fixture
def sample(tmp_path):
    a = Agent(tmp_path, Replay("{}"))
    db = a.db
    sid = a.create_session()
    q = "进行数值模拟"
    c = make_contract(db, sid, q, None, None, {})
    j = db.start(sid, q, None, dict(contract=c, pdes=0), [])
    job = db.job(j)
    t = Toolkit(db, job, lambda: None)
    m = t.run("solve_pde", dict(a=0.1, b=0.9, d=1, n=24, T=1, reason="测试替身"), "a")
    return db, job, t, m


def test_no_execution(tmp_path):
    job = Agent(tmp_path, Replay("{}")).send("请重新进行数值模拟")
    assert job["state"] == "insufficient"


@pytest.mark.parametrize(
    "change",
    [
        dict(id="0" * 16),
        dict(seed=100),
        dict(d=33),
        dict(a=0.2),
        dict(b=0.3),
        dict(n=99),
        dict(dt=0.02),
        dict(T=100),
        dict(weights={"count": 16}),
        dict(features={"count": 30}),
        dict(loss=0.001),
        dict(job="123"),
        dict(steady=True),
    ],
)
def test_wrong_reference(sample, change):
    db, j, t, m = sample
    with pytest.raises(ValueError):
        conclude(db, j, json.dumps(dict(references=[{"id": m["id"], **change}])), {})


def test_cross_target(sample):
    db, j, t, m = sample
    with pytest.raises(ValueError, match="冻结"):
        t.run(
            "evaluate_loss",
            dict(experiment_id=m["id"], weights=dict(count=6), reason="替身"),
            "b",
        )
    c = make_contract(
        db,
        j["sid"],
        "寻找圆斑",
        None,
        None,
        dict(criteria=dict(reason="用户要求", weights={"fraction": 3})),
    )
    assert c["goal"]["parent"] == m["objective"]
    with pytest.raises(ValueError, match="跨目标"):
        verify(db, j["sid"], m["id"], goal=c["goal"]["id"])


def test_wrong_math_and_unsupported_proof(tmp_path):
    a = Agent(tmp_path, Replay('{"formula":"J11=1+2uv","proof":"已证明"}'))
    job = a.send("你好")
    assert job["state"] == "insufficient" and "J11" not in job["answer"]
    f = facts(0.1, 0.9, 10)
    assert np.allclose(f["jacobian"], [[0.8, 1], [-1.8, -1]])
    assert np.allclose(f["band"], [0.2, 0.5])
    assert np.allclose(np.array(f["eigenvalues"])[:, 0], [-0.1, -0.1])
    assert "-1+2uv" in theory_text(0.1, 0.9, 10)
    assert not facts(0.1, 0.9, 1)["turing"]


def test_unverified_history(tmp_path):
    a = Agent(tmp_path, Replay("未核实的历史伪造证据XYZ"))
    j = a.send("进行数值模拟")
    a.provider = Replay('{"history":"未核实的历史伪造证据XYZ"}')
    last = a.send("请回顾之前实验", j["sid"])
    assert "历史伪造证据XYZ" not in a.provider.inputs[0]
    assert last["state"] == "insufficient"


def test_failed_pde(sample):
    db, j, t, m = sample
    with pytest.raises(ValueError):
        t.run("solve_pde", dict(a=0.1, b=0.9, d=10, dt=0.2, T=1, reason="测试"), "bad")
    assert len(db.experiments(j["sid"])) == 1
    assert any(x["kind"] == "failed_simulation" for x in db.events(j["id"]))


def test_artifact_damage(sample):
    db, j, t, m = sample
    (db.root / m["id"] / "fields.npz").write_bytes(b"broken")
    with pytest.raises(ValueError, match="摘要"):
        verify(db, j["sid"], m["id"])


def test_no_arbitrary_count(tmp_path):
    db = Agent(tmp_path).db
    sid = db.new()
    c = make_contract(db, sid, "寻找大小相近、分布均匀的圆形斑点", None, None, {})
    assert not {"count", "area"} & set(c["goal"]["targets"])
    assert (
        make_contract(db, sid, "使用5个未参与搜索的新随机种子进行验证", None, None, {})[
            "replicas"
        ]
        == 5
    )


def test_wrong_theory_receipt():
    from patternagent.formulas import check_theory_call

    with pytest.raises(ValueError, match="公式"):
        check_theory_call(
            "compute_jacobian", dict(a=0.1, b=0.9), [[2.8, 1], [-1.8, -1]]
        )


def test_no_key_no_reservation(tmp_path, monkeypatch):
    from patternagent import agent

    monkeypatch.setattr(
        agent, "settings", lambda: dict(model="deepseek-flash", configured=False)
    )
    a = Agent(tmp_path)
    j = a.send("请做一次新实验")
    assert j["state"] == "error" and a.db.usage()["calls"] == 0


def test_seed_lock_and_partition(tmp_path):
    from patternagent.evidence import stats

    db = Agent(tmp_path).db
    sid = db.new()
    c = make_contract(
        db,
        sid,
        "寻找圆斑",
        None,
        None,
        dict(criteria=dict(reason="小网格测试", n=48, T=1)),
    )
    j = db.start(sid, "寻找圆斑", None, dict(contract=c, pdes=0), [])
    t = Toolkit(db, db.job(j), lambda: None)
    cfg = dict(a=0.1, b=0.9, d=1, n=24, T=1, reason="测试")
    with pytest.raises(ValueError):
        t.run("solve_pde", dict(**cfg, seed=2000000), "bad")
    m = t.run("solve_pde", cfg, "candidate")
    other = t.run("solve_pde", dict(cfg, seed=3), "alternate")
    args = dict(experiment_id=m["id"], count=2, review=False, reason="留出")
    result = t.run("test_robustness", args, "new")
    assert result["results"][0]["review"]["holdout"]["n"] == 2
    with pytest.raises(ValueError, match="留出集"):
        t.run("solve_pde", cfg, "continue")
    with pytest.raises(ValueError, match="留出集"):
        t.run("test_robustness", args, "again")
    with pytest.raises(ValueError, match="必须沿用"):
        conclude(db, db.job(j), json.dumps(dict(candidate=other["id"])), {})
    state, out, record = conclude(
        db, db.job(j), json.dumps(dict(candidate=m["id"])), {}
    )
    assert not record["recommended"] and "不作最终推荐" in out
    rows = [r["data"] for r in db.experiments(sid)]
    with pytest.raises(ValueError, match="条件"):
        stats([rows[0], *rows[2:]], c["goal"])
    with pytest.raises(ValueError, match="重复"):
        stats([rows[1], rows[1]], c["goal"])
    assert (
        make_contract(db, sid, "重新验证", None, None, {})["holdout_start"]
        > rows[-1]["config"]["seed"]
    )


def test_new_experiment_cannot_be_downgraded(tmp_path):
    a = Agent(tmp_path, Replay('{"intent":"chat"}'))
    j = a.send("给我做一批新实验")
    assert j["state"] == "insufficient"
    assert not a.db.experiments(j["sid"])


def test_long_run_residual():
    from patternagent.solver import residual, solve

    m, x = solve(n=24, T=0.5, extend_to=6, d=1, eps=0)
    assert m["steady"] and m["stage"].startswith("长期复核")
    assert (
        len(m["milestones"]) == 2
        and residual(np.stack([x["u"][-1], x["v"][-1]]), 0.1, 0.9, 1) < 1e-12
    )
    with pytest.raises(ValueError):
        solve(steady_tol=1e-4)


def test_user_version_and_followup(tmp_path):
    a = Agent(tmp_path, Replay("{}"))
    j = a.send("你好")
    g0 = j["opts"]["contract"]["goal"]
    query = "寻找30个分布均匀的圆斑"
    s = a.send(query, j["sid"])
    g = s["opts"]["contract"]["goal"]
    assert (
        g["parent"] == g0["id"]
        and g["original"] == query
        and g["targets"]["count"] == 30
    )
    c = make_contract(a.db, j["sid"], "继续优化", None, None, {})
    assert c["goal"] == g
    c = make_contract(a.db, j["sid"], "寻找圆斑，不要求数量", None, None, {})
    assert c["goal"]["parent"] == g["id"] and "count" not in c["goal"]["targets"]
