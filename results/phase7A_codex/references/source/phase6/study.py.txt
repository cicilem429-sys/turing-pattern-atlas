from phase6.trial import *
from phase6.core import sha
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib, zipfile


def plan():
    jobs = []
    for suite, ids, methods, cap in [
        ("primary", range(15), "A0 A1 A2 B0 B1 B2", 24),
        ("strict", range(15), "S1 S2 S3", 12),
        ("count", range(18, 22), "A0 A1 A2 B0 B1 B2", 24),
        ("unknown", [0, 1, 5, 6, 10, 11], "A2 B2", 24),
        ("fine", range(15, 18), "A2 B2", 24),
        ("twin", range(15, 18), "A2 B2", 24),
    ]:
        for j in ids:
            for rep in range(1, 4):
                t = (
                    f"im{j:02d}"
                    if j < 15
                    else (
                        f"{suite}{j - 15}" if j < 18 else f"K{[10, 15, 18, 20][j - 18]}"
                    )
                )
                for m in methods.split():
                    jobs.append(
                        dict(
                            t=t,
                            j=j,
                            suite=suite,
                            name=f"{suite}_{j:02d}_{rep}_{m}",
                            method=m,
                            cap=cap,
                            rep=rep,
                            k=None if j < 18 else int(t[1:]),
                            img=f"blind/{t}.png" if j < 18 else None,
                            seed=(
                                6300000 + 10 * j + rep
                                if suite == "unknown"
                                else 6200000 + j
                                if j < 18
                                else 6250000 + 10 * j + rep
                            ),
                            unknown=suite == "unknown",
                            rng=7000000 + 50000 * j + 5000 * rep,
                        )
                    )
    return [jobs[i] for i in np.random.default_rng(6498273).permutation(len(jobs))]


def freeze():
    assert not (R / "frozen.json").exists()
    tasks = plan()
    save("plan.json", tasks)
    print(Counter(x["suite"] for x in tasks), sum(x["cap"] for x in tasks))
    paths = [
        R / "plan.json",
        R / "PHASE6_PROTOCOL.md",
        R / "versions.txt",
        R.parent / "phase4/model.json",
        *R.glob("*.py"),
        *R.parent.glob("patternagent/*.py"),
        *R.parent.glob("phase4/*.py"),
    ]
    snap = R / "source.zip"
    with zipfile.ZipFile(snap, "x") as z:
        for path in paths:
            z.write(path, path.relative_to(R.parent))
    save("frozen.json", {os.path.relpath(p, R): sha(p) for p in paths + [snap]})


def status():
    return Counter(
        load(p)["state"]
        if (p := R / "runs" / c["name"] / "status.json").exists()
        else "pending"
        for c in load("plan.json")
    )


def finalize():
    locks = []
    for c in load("plan.json"):
        n = c["name"]
        p = R / "runs" / n / "final.json"
        z = load(p)
        assert z["config"] == c
        x = z["rows"][z["index"] - 1] if z["index"] else None
        locks.append(
            dict(**c, index=z["index"], theta=x["theta"] if x else None, digest=sha(p))
        )
    if (R / "lock.json").exists():
        assert load("lock.json") == locks
    else:
        save("lock.json", locks)
    return locks


def follow(locks):
    tasks = []
    for c in locks:
        if not c["theta"]:
            continue
        n = c["name"]
        j = c["j"]

        def add(path, seed, **kw):
            tasks.append((path, c["theta"], seed, c["img"], c["k"], kw))

        for k in range(5):
            add(f"hold/{n}/{k}", 6700000 + 100 * j + c["rep"] * 10 + k)
        if c["suite"] in ["fine", "twin"]:
            add("recheck/" + n, c["seed"], n=144, dt=0.025)
        if c["rep"] == 1 and j in [0, 5, 10, 21] and c["suite"] in ["primary", "count"]:
            add("replay/" + n, c["seed"], frames=41)
    return tasks


def verify_one(q):
    if not stopped():
        run(q)


def main():
    for f, h in load("frozen.json").items():
        assert sha(R / f) == h, f
    for t, h in load("blind.json").items():
        assert sha(R / f"blind/{t}.png") == h
    if not (R / "start.json").exists():
        save(
            "start.json",
            dict(
                time=time.time(),
                blind=sha(R / "blind.json"),
                freeze=sha(R / "frozen.json"),
            ),
        )
    assert load("start.json")["blind"] == sha(R / "blind.json")
    launch(load("plan.json"), 11)
    if stopped():
        return
    locks = finalize()
    print("locked", time.time(), status(), flush=True)
    tasks = follow(locks)
    with ProcessPoolExecutor(11) as ex:
        list(ex.map(verify_one, tasks))
    if not stopped():
        save("done.json", dict(steps=len(tasks), time=time.time()))


if __name__ == "__main__":
    if "freeze" in sys.argv:
        freeze()
    else:
        main()
