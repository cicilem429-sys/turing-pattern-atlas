"""Resumable controller. STOP file pauses at the next step."""

from phase5.trial import task, launch, stopped, grid
from phase5.core import load, save, R, sha, batch
import numpy as np
import time, sys


def design():
    tasks = []
    for t in "ABCDuvwxyz":
        for j in range(1, 5 if t in "ABCD" else 4):
            tasks.extend([task(m, t, j) for m in range(1, 7)])
            if t in "AC" and j <= 3:
                tasks.append(task(7, t, j))
    tasks = [tasks[i] for i in np.random.default_rng(938181).permutation(len(tasks))]
    save("plan.json", tasks)
    save("grid.json", {c["name"]: grid(c["rng"]) for c in tasks if c["method"] == 2})


def state():
    a = {}
    for c in load("plan.json"):
        k = c["name"]
        p = R / "runs" / k
        a[k] = (
            load(p / "status.json")["state"]
            if (p / "status.json").exists()
            else "pending"
        )
    save("state.json", a)
    return a


def lock():
    locked = []
    for c in load("plan.json"):
        f = load("runs/" + c["name"] + "/final.json")
        assert f["config"] == c
        x = f["rows"][f["index"] - 1] if f["index"] else None
        locked.append(
            dict(
                **c,
                index=f["index"],
                theta=x["theta"] if x else None,
                hash=sha(R / "runs" / c["name"] / "final.json"),
            )
        )
    if (R / "lock.json").exists():
        assert load("lock.json") == locked
    else:
        save("lock.json", locked)
    return locked


def check(r):
    from phase5.core import run

    if stopped():
        return
    y = run(r)
    if r[0].startswith("replay/"):
        base = load("runs/" + r[0].split("/")[1] + "/final.json")
        x = base["rows"][base["index"] - 1]
        assert y["loss"] == x["loss"] and y["f"] == x["f"]


def follow():
    from concurrent.futures import ProcessPoolExecutor

    tasks = []
    for v in lock():
        if v["theta"] is None:
            continue

        def add(p, seed, **opt):
            tasks.append((p, v["theta"], seed, v["img"], v["k"], opt))

        n = v["name"]
        for j in range(5):
            add(
                f"hold/{n}/{j}",
                940000 + 100 * "ABCDuvwxyz".index(v["t"]) + 10 * v["rep"] + j,
            )
        add("replay/" + n, v["seed"], frames=41)
        if v["rep"] == 1 and v["t"] in "ADyz":
            add("gridcheck/" + n, v["seed"], n=144)
            add("half/" + n, v["seed"], dt=0.025)
    with ProcessPoolExecutor(9) as ex:
        list(ex.map(check, tasks))
    if not stopped():
        save("finished.json", dict(steps=len(tasks), time=time.time()))


def main():
    for p, h in load("freeze.json").items():
        assert sha(R / p) == h, p
    for t in "uvwxyz":
        assert (R / "blind" / f"{t}.png").exists()
    state()
    launch(load("plan.json"), 11)
    if not stopped():
        print("LOCKING", time.time(), flush=True)
        state()
        follow()


if __name__ == "__main__":
    if sys.argv[1:] == ["design"]:
        design()
    else:
        main()
