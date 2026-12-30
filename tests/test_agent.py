"""Isolated protocol tests. No calls to any external service."""

import io
import json
import threading
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from patternagent import Agent
from patternagent.api import create_app
from patternagent.provider import APIError
from patternagent.search import suggest
from patternagent.solver import solve


class Protocol:
    def __init__(self, steps):
        self.steps = iter(steps)
        self.payloads = []

    def request(self, payload):
        self.payloads.append(json.dumps(payload))
        step = next(self.steps)
        if isinstance(step, Exception):
            raise step
        msg = dict(role="assistant", content="{}")
        if step:
            name, args = step
            msg["tool_calls"] = [
                dict(
                    id=str(len(self.payloads)),
                    type="function",
                    function=dict(
                        name=name,
                        arguments=json.dumps(dict(reason="unit test", **args)),
                    ),
                )
            ]
        return dict(
            usage=dict(total_tokens=30, prompt_tokens=20, completion_tokens=10),
            choices=[dict(message=msg, finish_reason="tool_calls" if step else "stop")],
        )


def wait(a, j):
    for _ in range(500):
        r = a.db.job(j)
        if (
            r["state"] not in ("running", "pausing", "stopping")
            and (a.db.root / j / "audit.json").exists()
        ):
            return r
        time.sleep(0.02)
    pytest.fail("timeout")


def test_multiturn(tmp_path):
    p = Protocol([("compute_equilibrium", {"a": 0.1, "b": 0.9}), None, None])
    a = Agent(tmp_path, p)
    j = a.send("one")
    assert j["state"] == "done"
    assert json.loads(p.payloads[1])["messages"][-1]["role"] == "tool"
    b = Agent(tmp_path, p)
    j2 = b.send("two", j["sid"])
    assert "PatternAgent" in j2["answer"] and len(p.payloads) == 3
    assert json.loads(p.payloads[2])["messages"][-1]["content"] == "two"
    assert b.db.usage()["tokens"] == 90


def test_image_http(tmp_path):
    p = Protocol(
        [
            ("analyze_target_image", {}),
            ("solve_pde", dict(a=0.1, b=0.9, d=10, T=180, n=32, use_image=True)),
            None,
        ]
    )
    a = Agent(tmp_path, p)
    c = TestClient(create_app(a))
    sid = c.post("/api/sessions").json()["id"]
    assert c.patch("/api/sessions/" + sid, data={"title": "renamed"}).is_success
    assert c.get("/api/sessions").json()[0]["title"] == "renamed"
    assert c.get("/files/.env").status_code == 404
    assert (
        c.post(
            "/api/chat",
            headers={"origin": "https://example.org"},
            data={"message": "x"},
        ).status_code
        == 403
    )
    _, x = solve(T=180, n=32, frames=2, seed=42)
    im = io.BytesIO()
    Image.fromarray((x["u"][-1] * 90).clip(0, 255).astype("uint8")).save(
        im, format="PNG"
    )
    j = c.post(
        "/api/chat",
        files={"image": ("example.png", im.getvalue(), "image/png")},
        data={"session_id": sid, "message": "compare"},
    ).json()["id"]
    assert wait(a, j)["state"] == "verified"
    assert all("data:image" not in s and "example.png" not in s for s in p.payloads)
    m = c.get("/api/sessions/" + sid + "/experiments").json()[0]["data"]
    assert m["target_image"] and m["score"]["loss"] < 0.2
    assert c.get("/files/" + m["id"] + "/fields.npz").content.startswith(b"PK")
    assert c.get("/files/" + j + "/report.md").is_success


@pytest.mark.parametrize("opt", [dict(cny=0.00001), dict(tokens=10)])
def test_preflight(tmp_path, opt):
    p = Protocol([])
    job = Agent(tmp_path, p).send("budget", options=opt)
    assert job["state"] == "error" and not p.payloads


def test_retry_and_limit(tmp_path):
    p = Protocol([APIError("retry", True), None])
    a = Agent(tmp_path, p)
    j = a.send("retry", options={"calls": 2})
    assert j["state"] == "done" and a.db.usage()["pending"] == 1
    p = Protocol([("compute_equilibrium", {"a": 0.1, "b": 0.9})])
    assert Agent(tmp_path, p).send("one", options={"calls": 1})["state"] == "error"


def test_pause_and_stop(tmp_path):
    entered, gate = threading.Event(), threading.Event()

    class Slow(Protocol):
        def request(self, payload):
            entered.set()
            gate.wait(4)
            return super().request(payload)

    a = Agent(tmp_path, Slow([None]))
    j = a.send("pause", background=True)["id"]
    assert entered.wait(2)
    a.control(j, "pause")
    gate.set()
    assert wait(a, j)["state"] == "paused"
    assert a.control(j, "resume", False)["state"] == "done"
    assert a.db.usage()["calls"] == 1
    entered.clear()
    gate.clear()
    a.provider = Slow([None])
    j = a.send("stop", background=True)["id"]
    assert entered.wait(2)
    a.control(j, "stop")
    gate.set()
    assert wait(a, j)["state"] == "stopped"


def test_pde_attempt_budget(tmp_path):
    args = dict(a=0.1, b=0.9, d=10, n=96, T=1, dt=0.05)
    p = Protocol([("solve_pde", dict(**args, seed=22)), ("solve_pde", args)])
    a = Agent(tmp_path, p)
    j = a.send("budget", options={"pdes": 1})
    assert "PDE" in j["error"] and len(a.db.experiments(j["sid"])) == 1


@pytest.mark.parametrize("method", ["grid", "random", "bayes", "local"])
def test_search(method):
    bounds = [(0.05, 0.25), (0.75, 1.45), (8, 40)]
    past = [([0.1, 0.9, 10], 0.4), ([0.2, 1.2, 12], 0.8)]
    x = suggest(method, bounds, 4, 0, past, True)
    assert all(lower <= v <= h for (lower, h), v in zip(bounds, x))
    assert x == suggest(method, bounds, 4, 0, past, True)


def test_plain_feedback(tmp_path):
    p = Protocol([("solve_pde", dict(a=0.1, b=0.9, d=10, n=32, T=2)), None])
    a = Agent(tmp_path, p)
    assert a.send("no prior", options={"variant": "plain"})["state"] == "verified"
    payload = json.loads(p.payloads[-1])
    assert "check_turing_conditions" not in [
        t["function"]["name"] for t in payload["tools"]
    ]
    result = json.loads(payload["messages"][-1]["content"])
    assert "turing" not in result and "dominant" not in result
    assert result["similarity"] == 1 - result["loss"]


def test_recover(tmp_path):
    a = Agent(tmp_path, Protocol([None]))
    from patternagent.agent import Options
    from patternagent.goals import make_contract

    j = a.db.start(
        a.create_session(),
        "recover",
        None,
        dict(
            **Options().model_dump(),
            contract=make_contract(a.db, "", "recover", None, None, {}),
        ),
        [{"role": "user", "content": "recover"}],
    )
    a.recover()
    assert a.db.job(j)["state"] == "paused"
    assert a.control(j, "resume", False)["state"] == "done"


def test_lock(tmp_path):
    a = Agent(tmp_path, Protocol([]))
    with pytest.raises(ValueError, match="锁定"):
        a.send("no image", options={"lock_image": True})
