import numpy as np
import pytest

from patternagent import Agent
from patternagent.evidence import memory, verify
from patternagent.goals import evaluate, make_contract
from patternagent.spot_protocol import measure, protocol
from patternagent.tools import Toolkit


def test_mirrored_components():
    y, x = np.mgrid[:256, :256] + 0.5
    z = (
        ((x - 90) ** 2 + (y - 100) ** 2 < 20**2)
        | (x**2 + (y - 80) ** 2 < 20**2)
        | ((x - 200) ** 2 + (y - 190) ** 2 < 20**2)
    ).astype(float)
    z[210:250, 120:123] = 1
    f = measure(z)
    assert f["count"] == 3 and f["components"] == 4 and f["boundary"] == 1
    assert f["impurity"] > 0 and f["area_cv"] < 0.01
    g = protocol("inverse", count=3)
    assert (
        evaluate(dict(f, circularity=1), g)["loss"]
        < evaluate(dict(f, circularity=0.9), g)["loss"]
    )
    assert evaluate(dict(f, fraction=0.5), g) == evaluate(f, g)


def test_conditions_and_lock(tmp_path):
    db = Agent(tmp_path).db
    sid = db.new()
    q = "寻找约15个圆形斑点"
    c = make_contract(
        db,
        sid,
        q,
        None,
        None,
        dict(criteria=dict(reason="独立预实验", study="inverse")),
    )
    g = c["goal"]
    assert g["targets"]["count"] == 15 and "fraction" not in g["targets"]
    j = db.start(sid, q, None, dict(contract=c, pdes=60), [])
    t = Toolkit(db, db.job(j), lambda: None)
    with pytest.raises(ValueError, match="范围"):
        t.run("solve_pde", dict(a=0.001, b=1, d=10, reason="越界"), "bad")
    m = t.run(
        "solve_pde",
        dict(a=0.1, b=0.9, d=10, T=10, n=48, seed=4, reason="检查固定配置"),
        "first",
    )
    assert (
        m["config"]["seed"] == 731
        and m["config"]["n"] == 96
        and m["config"]["T"] == 300
    )
    verify(db, sid, m["id"], j, g["id"])
    db.log(j, "verified", dict(focus=m["id"], goal=g["id"]))
    db.update(j, state="verified")
    c2 = make_contract(db, sid, "对刚才候选使用5个新种子进行验证", None, None, {})
    assert (
        c2["goal"] == g
        and c2["baseline"] == m["id"]
        and c2["holdout_start"] == 3200000
        and c2["task"] == "robust"
    )
    assert memory(db, sid, g)["runs"][0]["id"] == m["id"]


def test_refinement_inherits_real_initial_data(tmp_path):
    db = Agent(tmp_path).db
    sid = db.new()
    q = "进行数值实验"
    c = make_contract(
        db, sid, q, None, None, dict(criteria=dict(reason="检查加密", study="map"))
    )
    j = db.start(sid, q, None, dict(contract=c, pdes=2), [])
    t = Toolkit(db, db.job(j), lambda: None)
    t.run(
        "solve_pde",
        dict(a=0.1, b=1, d=20, n=64, T=100, dt=0.025, seed=42, reason="加密回归"),
        "ref",
    )
    x, y = [r["data"] for r in db.experiments(sid)]
    assert x["flagged"] and y["parent"] == x["id"]
    assert dict(x["config"], n=192) == y["config"]


def test_combined_hit():
    from patternagent.evidence import stats
    from patternagent.spot_protocol import qualifies

    g = dict(protocol("inverse", count=20), beta=0.5)
    f = dict(
        count=17, flat=False, area_cv=0.1, nn_cv=0.1, circularity=0.99, impurity=0.0
    )
    m = dict(
        objective=g,
        features=f,
        score=evaluate(f, g),
        flagged=False,
        config=dict(**g["final"], seed=731, a=0.1, b=1, d=30),
        steady=False,
    )
    assert (
        m["score"]["loss"] < 0.15 and not qualifies(m) and stats([m], g)["success"] == 0
    )
    m["features"]["count"] = 18
    m["score"] = evaluate(f, g)
    assert qualifies(m)
    m["flagged"] = True
    assert not qualifies(m)
